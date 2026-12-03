import os, re, sqlite3, json, time
from pathlib import Path
from typing import Optional
from urllib.parse import quote_plus, urlparse

import requests
from bs4 import BeautifulSoup
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

APP_NAME = "KAREN AI"
VERSION = "0.4.0"
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
TOKEN = os.getenv("KAREN_API_TOKEN", "")
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
DB_PATH = DATA_DIR / "karen_local.sqlite3"

app = FastAPI(title=APP_NAME, version=VERSION,
              description="Experimental research, memory and skill-learning assistant")
app.mount("/static", StaticFiles(directory="web"), name="static")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS local_knowledge (
        id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT, answer TEXT,
        keywords TEXT, sources TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    con.commit()
    return con

def require_admin(auth):
    if not TOKEN:
        raise HTTPException(503, "KAREN_API_TOKEN is not configured on the server")
    if auth != f"Bearer {TOKEN}":
        raise HTTPException(401, "Invalid admin token")

def sb_headers():
    return {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}",
            "Content-Type": "application/json", "Prefer": "return=representation"}

def sb_ready():
    return bool(SUPABASE_URL and SUPABASE_KEY)

def save_knowledge(question, answer, keywords=None, sources=None, verified=False):
    keywords = keywords or []
    sources = sources or []
    con = db()
    con.execute("INSERT INTO local_knowledge(question,answer,keywords,sources) VALUES(?,?,?,?)",
                (question, answer, json.dumps(keywords, ensure_ascii=False),
                 json.dumps(sources, ensure_ascii=False)))
    con.commit()
    con.close()
    if sb_ready():
        payload = {"trigger_text": question, "answer_text": answer,
                   "keywords": keywords, "source_urls": sources, "verified": verified}
        r = requests.post(f"{SUPABASE_URL}/rest/v1/karen_knowledge",
                          headers=sb_headers(), json=payload, timeout=20)
        if not r.ok:
            raise RuntimeError(f"Supabase save failed ({r.status_code}): {r.text[:500]}")

def get_knowledge(limit=250):
    rows = []
    con = db()
    rows.extend([dict(x) for x in con.execute(
        "SELECT question,answer,keywords,sources,created_at FROM local_knowledge ORDER BY id DESC LIMIT ?",
        (limit,)).fetchall()])
    con.close()
    if sb_ready():
        r = requests.get(f"{SUPABASE_URL}/rest/v1/karen_knowledge",
                         headers=sb_headers(),
                         params={"select":"trigger_text,answer_text,keywords,source_urls,created_at",
                                 "order":"created_at.desc","limit":str(limit)}, timeout=20)
        if r.ok:
            for x in r.json():
                rows.append({"question":x.get("trigger_text",""),
                             "answer":x.get("answer_text",""),
                             "keywords":json.dumps(x.get("keywords") or [],ensure_ascii=False),
                             "sources":json.dumps(x.get("source_urls") or [],ensure_ascii=False),
                             "created_at":x.get("created_at","")})
    return rows

def tokens(s):
    return set(re.findall(r"[\w+#.-]{2,}", (s or "").lower()))

def find_memory(question):
    q = tokens(question)
    best, score = None, 0
    for item in get_knowledge():
        try:
            kw = item.get("keywords","[]")
            kw = json.loads(kw) if isinstance(kw,str) else kw
        except Exception:
            kw = []
        searchable = tokens(item.get("question","") + " " + item.get("answer","") + " " + " ".join(kw))
        overlap = len(q & searchable) / max(1, len(q))
        if overlap > score:
            best, score = item, overlap
    if best and score >= 0.45:
        return best
    return None

def search_web(query, max_results=5):
    """Search Google and extract organic results."""
    from urllib.parse import quote_plus, urlparse, parse_qs

    url = "https://www.google.com/search?q=" + quote_plus(query) + "&num=" + str(max_results)

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Linux; Android 10) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Mobile Safari/537.36"
        ),
        "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8"
    }

    response = requests.get(url, headers=headers, timeout=20)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    seen = set()

    for heading in soup.select("a:has(h3)"):
        h3 = heading.select_one("h3")
        href = heading.get("href", "")

        if not h3 or not href:
            continue

        if href.startswith("/url?"):
            params = parse_qs(urlparse(href).query)
            href = params.get("q", params.get("url", [""]))[0]

        parsed = urlparse(href)

        if parsed.scheme not in ("http", "https"):
            continue

        if parsed.netloc.endswith("google.com"):
            continue

        if href in seen:
            continue

        seen.add(href)

        parent = heading.parent
        snippet = parent.get_text(" ", strip=True)

        results.append({
            "title": h3.get_text(" ", strip=True),
            "url": href,
            "snippet": snippet[:700]
        })

        if len(results) >= max_results:
            break

    return results


def extract_page(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return ""
    # Fetch only ordinary public web pages; block local/private hosts.
    host = parsed.hostname.lower()
    if host in {"localhost","127.0.0.1"} or host.endswith(".local"):
        return ""
    r = requests.get(url, headers={"User-Agent":"Mozilla/5.0 (compatible; KAREN-AI/0.4)"},
                     timeout=12, allow_redirects=True)
    if not r.ok or "text/html" not in r.headers.get("content-type","").lower():
        return ""
    soup = BeautifulSoup(r.text[:1_500_000], "html.parser")
    for tag in soup(["script","style","nav","footer","header","noscript","form"]):
        tag.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ",strip=True))
    return text[:3500]

def make_research_answer(question, results):
    # This is an extractive research digest, not a human-level language model.
    chunks = []
    for item in results[:4]:
        snippet = item.get("snippet","").strip()
        if not snippet:
            try:
                snippet = extract_page(item["url"])[:650]
            except Exception:
                snippet = ""
        if snippet:
            chunks.append(f"• {item['title']}: {snippet[:650]}")
    if not chunks:
        return ("در جست‌وجو منبع قابل‌استفاده‌ای پیدا نکردم. سؤال را دقیق‌تر بپرس یا "
                "اطلاعات را از پنل مدیر به من آموزش بده.")
    return ("من این موضوع را در وب بررسی کردم. خلاصه‌ی اولیه‌ی منابع:\n\n" +
            "\n\n".join(chunks) +
            "\n\nاین پاسخ یک خلاصه‌ی استخراجی از منابع است، نه نتیجه‌ی یک مدل زبانی "
            "پیشرفته؛ اطلاعات مهم را با منابع اصلی بررسی کن.")

def safe_code_check(text):
    # Syntax-only validation; never executes submitted code.
    try:
        import ast
        ast.parse(text)
        return {"language":"python","valid_syntax":True,
                "note":"فقط ساختار نحوی بررسی شد؛ کد اجرا نشده است."}
    except SyntaxError as e:
        return {"language":"python","valid_syntax":False,
                "error":f"خط {e.lineno}: {e.msg}"}

class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=2500)
    allow_web: bool = True

class LearnInput(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    answer: str = Field(min_length=10, max_length=12000)
    keywords: list[str] = Field(default_factory=list, max_length=30)
    sources: list[str] = Field(default_factory=list, max_length=10)
    verified: bool = False

class ResearchInput(BaseModel):
    query: str = Field(min_length=3, max_length=500)

@app.get("/", response_class=HTMLResponse)
def home():
    return Path("web/index.html").read_text(encoding="utf-8")

@app.get("/admin", response_class=HTMLResponse)
def admin():
    return Path("web/admin.html").read_text(encoding="utf-8")

@app.get("/health")
def health():
    return {"ok":True,"name":APP_NAME,"version":VERSION,
            "supabase_configured":sb_ready(),"web_search":"DuckDuckGo HTML"}

@app.get("/api/status")
def status():
    # Keep the status indicator fast: do not wait for a remote Supabase request.
    con = db()
    count = con.execute("SELECT COUNT(*) FROM local_knowledge").fetchone()[0]
    con.close()
    return {"name":APP_NAME,"version":VERSION,"knowledge_items":count,
            "supabase_configured":sb_ready(),
            "learning_mode":"research + retrieval + reviewed memory",
            "model_note":"No neural model training is performed in v0.4."}

@app.post("/api/chat")
def chat(body: ChatInput):
    item = find_memory(body.message)
    if item:
        return {"answer":item["answer"],"mode":"memory",
                "sources":json.loads(item.get("sources") or "[]") if isinstance(item.get("sources"),str) else item.get("sources",[])}
    if not body.allow_web:
        return {"answer":"این موضوع هنوز در حافظه‌ام نیست. اجازه جست‌وجوی وب داده نشده است.",
                "mode":"not_found","sources":[]}
    try:
        results = search_web(body.message)
        answer = make_research_answer(body.message, results)
        urls = [x["url"] for x in results]
        # Web findings are stored as unverified, so they are not silently treated as trusted facts.
        save_knowledge(body.message, answer,
                       keywords=list(tokens(body.message))[:20],
                       sources=urls, verified=False)
        return {"answer":answer,"mode":"web_research_unverified",
                "sources":results,"saved":True,
                "notice":"یافته وب ذخیره شد اما هنوز تأییدشده نیست."}
    except Exception as e:
        return {"answer":f"جست‌وجوی وب فعلاً موفق نشد: {str(e)[:250]}",
                "mode":"search_error","sources":[]}

@app.post("/api/research")
def research(body: ResearchInput, authorization: Optional[str] = Header(default=None)):
    require_admin(authorization)
    results = search_web(body.query)
    answer = make_research_answer(body.query, results)
    save_knowledge(body.query, answer, list(tokens(body.query))[:20],
                   [x["url"] for x in results], verified=False)
    return {"answer":answer,"results":results,"saved":True,"verified":False}

@app.post("/api/teach")
def teach(body: LearnInput, authorization: Optional[str] = Header(default=None)):
    require_admin(authorization)
    save_knowledge(body.question, body.answer, body.keywords, body.sources, body.verified)
    return {"ok":True,"saved":True,"verified":body.verified}

@app.get("/api/skills")
def skills():
    return {"skills":[
        {"name":"web_research","status":"enabled","description":"جست‌وجو و خلاصه‌سازی استخراجی وب"},
        {"name":"long_term_memory","status":"enabled","description":"حافظه محلی و Supabase"},
        {"name":"knowledge_learning","status":"enabled","description":"ذخیره دانش با وضعیت تأیید"},
        {"name":"python_syntax_check","status":"enabled","description":"بررسی نحوی پایتون بدون اجرا"}
    ]}

@app.post("/api/check-code")
def check_code(body: dict):
    code = str(body.get("code",""))
    if len(code) > 12000:
        raise HTTPException(413,"Code too long")
    return safe_code_check(code)

@app.get("/api/memory")
def memory_list(authorization: Optional[str] = Header(default=None), limit:int=30):
    require_admin(authorization)
    return {"items":get_knowledge(min(max(limit,1),100))}

@app.get("/docs-link")
def docs_link():
    return {"docs":"/docs","health":"/health"}

import os
import re
import json
import sqlite3
import socket
import ipaddress
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

APP_NAME = "KAREN AI"
VERSION = "0.4.1"
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "karen_local.sqlite3"
TOKEN = os.getenv("KAREN_API_TOKEN", "").strip()
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
SEARCH_BACKENDS = ("duckduckgo", "bing", "brave", "google")

app = FastAPI(title=APP_NAME, version=VERSION,
              description="Experimental web research and knowledge retrieval")
app.mount("/static", StaticFiles(directory="web"), name="static")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS local_knowledge (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question TEXT NOT NULL, answer TEXT NOT NULL,
        keywords TEXT NOT NULL DEFAULT '[]', sources TEXT NOT NULL DEFAULT '[]',
        verified INTEGER NOT NULL DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    # Upgrade an older local database safely.
    cols = {row[1] for row in con.execute("PRAGMA table_info(local_knowledge)")}
    if "verified" not in cols:
        con.execute("ALTER TABLE local_knowledge ADD COLUMN verified INTEGER NOT NULL DEFAULT 0")
    con.commit()
    return con

def sb_ready():
    return bool(SUPABASE_URL and SUPABASE_KEY)

def sb_headers():
    return {"apikey": SUPABASE_KEY, "Authorization": "Bearer " + SUPABASE_KEY,
            "Content-Type": "application/json"}

def require_admin(auth):
    if not TOKEN:
        raise HTTPException(503, "KAREN_API_TOKEN در تنظیمات Render ثبت نشده است.")
    if auth != "Bearer " + TOKEN:
        raise HTTPException(401, "توکن مدیر نادرست است.")

def normalize(text):
    text = (text or "").lower().replace("ي", "ی").replace("ك", "ک")
    return re.sub(r"\s+", " ", text).strip()

def tokens(text):
    return set(re.findall(r"[\w+#.-]{2,}", normalize(text)))

def save_knowledge(question, answer, keywords=None, sources=None, verified=False):
    question, answer = question.strip(), answer.strip()
    if not question or not answer:
        raise ValueError("پرسش و پاسخ خالی قابل ذخیره نیست.")
    keywords = list(dict.fromkeys(str(x).strip()[:60] for x in (keywords or []) if str(x).strip()))[:30]
    sources = list(dict.fromkeys(str(x).strip()[:1000] for x in (sources or []) if str(x).startswith("https://")))[:10]
    con = db()
    con.execute("""INSERT INTO local_knowledge(question,answer,keywords,sources,verified)
                   VALUES(?,?,?,?,?)""",
                (question, answer, json.dumps(keywords, ensure_ascii=False),
                 json.dumps(sources, ensure_ascii=False), int(bool(verified))))
    con.commit()
    con.close()
    # Supabase is a second copy. A temporary Supabase outage must not lose local learning.
    if sb_ready():
        try:
            payload = {"trigger_text": question, "answer_text": answer,
                       "keywords": keywords, "source_urls": sources,
                       "verified": bool(verified)}
            r = requests.post(SUPABASE_URL + "/rest/v1/karen_knowledge",
                              headers={**sb_headers(), "Prefer":"return=minimal"},
                              json=payload, timeout=12)
            if not r.ok:
                return {"local_saved": True, "supabase_saved": False,
                        "supabase_error": f"HTTP {r.status_code}: {r.text[:180]}"}
            return {"local_saved": True, "supabase_saved": True}
        except requests.RequestException as exc:
            return {"local_saved": True, "supabase_saved": False,
                    "supabase_error": str(exc)[:180]}
    return {"local_saved": True, "supabase_saved": False, "supabase_error": "Supabase تنظیم نشده است."}

def get_knowledge(limit=250):
    rows = []
    con = db()
    local = con.execute(
        "SELECT question,answer,keywords,sources,verified,created_at FROM local_knowledge ORDER BY id DESC LIMIT ?",
        (limit,)).fetchall()
    rows.extend([dict(x) for x in local])
    con.close()
    if sb_ready():
        try:
            r = requests.get(SUPABASE_URL + "/rest/v1/karen_knowledge",
                headers=sb_headers(),
                params={"select":"trigger_text,answer_text,keywords,source_urls,verified,created_at",
                        "order":"created_at.desc","limit":str(limit)}, timeout=12)
            if r.ok:
                for x in r.json():
                    rows.append({"question":x.get("trigger_text",""),
                        "answer":x.get("answer_text",""),
                        "keywords":json.dumps(x.get("keywords") or [], ensure_ascii=False),
                        "sources":json.dumps(x.get("source_urls") or [], ensure_ascii=False),
                        "verified":bool(x.get("verified",False)),
                        "created_at":x.get("created_at","")})
        except (requests.RequestException, ValueError):
            pass
    # Deduplicate local + remote copies.
    unique, seen = [], set()
    for row in rows:
        key = (row.get("question","").strip(), row.get("answer","").strip())
        if key not in seen:
            seen.add(key)
            unique.append(row)
    return unique[:limit * 2]

def find_memory(question):
    q = tokens(question)
    if not q:
        return None
    best, best_score = None, 0.0
    for item in get_knowledge():
        try:
            kw = item.get("keywords", "[]")
            kw = json.loads(kw) if isinstance(kw, str) else kw
        except (ValueError, TypeError):
            kw = []
        hay = tokens(item.get("question","") + " " + item.get("answer","") + " " + " ".join(kw))
        overlap = len(q & hay) / max(1, len(q))
        # Small preference for entries manually reviewed by the admin.
        score = overlap + (0.08 if item.get("verified") in (True, 1, "true") else 0)
        if score > best_score:
            best, best_score = item, score
    return best if best and best_score >= 0.42 else None

def search_web(query, max_results=5):
    """Try providers separately. One broken provider must not abort all search."""
    errors = []
    for backend in SEARCH_BACKENDS:
        try:
            raw = DDGS().text(query, max_results=max_results, backend=backend,
                              region="wt-wt", safesearch="moderate")
            output = []
            for item in raw or []:
                url = item.get("href") or item.get("url") or ""
                if not url.startswith("https://"):
                    continue
                output.append({"title":str(item.get("title") or "بدون عنوان")[:300],
                               "url":url[:1000],
                               "snippet":str(item.get("body") or item.get("snippet") or "")[:1800]})
            if output:
                return output, {"backend":backend, "errors":errors}
            errors.append(backend + ": no results")
        except Exception as exc:
            errors.append(backend + ": " + str(exc).replace("\n"," ")[:180])
    return [], {"backend":None, "errors":errors}

def extract_page(url):
    # Fetch only HTTPS public IP destinations; do not follow redirects.
    try:
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname:
            return ""
        host = parsed.hostname
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        if not addresses:
            return ""
        for addr in addresses:
            ip = ipaddress.ip_address(addr[4][0])
            if not ip.is_global:
                return ""
        response = requests.get(url, headers={"User-Agent":"Mozilla/5.0 KAREN-AI/0.4.1"},
                                timeout=8, allow_redirects=False, stream=True)
        if response.status_code != 200 or "text/html" not in response.headers.get("content-type","").lower():
            response.close()
            return ""
        body = response.raw.read(700_000, decode_content=True)
        response.close()
        soup = BeautifulSoup(body, "html.parser")
        for tag in soup(["script","style","nav","footer","header","noscript","form"]):
            tag.decompose()
        return re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:2500]
    except Exception:
        return ""

def make_research_answer(results):
    chunks = []
    for item in results[:4]:
        snippet = item.get("snippet","").strip()
        if not snippet:
            snippet = extract_page(item["url"])[:600]
        if snippet:
            chunks.append(f"• {item['title']}: {snippet[:600]}")
    if not chunks:
        return ""
    return ("نتیجهٔ اولیهٔ جست‌وجوی وب:\n\n" + "\n\n".join(chunks) +
            "\n\nتوجه: این یافته‌ها هنوز تأیید نشده‌اند؛ برای اطلاعات مهم، منبع اصلی را بررسی کن.")

def safe_code_check(code):
    import ast
    try:
        ast.parse(code)
        return {"language":"python","valid_syntax":True,
                "note":"فقط نحو بررسی شد؛ کد اجرا نشده است."}
    except SyntaxError as exc:
        return {"language":"python","valid_syntax":False,
                "error":f"خط {exc.lineno}: {exc.msg}"}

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
    return {"ok":True, "name":APP_NAME, "version":VERSION,
            "supabase_configured":sb_ready(), "search_backends":list(SEARCH_BACKENDS)}

@app.get("/api/status")
def status():
    con = db()
    count = con.execute("SELECT COUNT(*) FROM local_knowledge").fetchone()[0]
    con.close()
    return {"name":APP_NAME, "version":VERSION, "local_knowledge_items":count,
            "supabase_configured":sb_ready(),
            "learning_mode":"web research + retrieval + reviewed memory",
            "search_backends":list(SEARCH_BACKENDS),
            "model_note":"این نسخه مدل عصبی بزرگ آموزش نمی‌دهد؛ جست‌وجو و بازیابی دانش انجام می‌دهد."}

@app.post("/api/chat")
def chat(body: ChatInput):
    item = find_memory(body.message)
    if item:
        try:
            sources = json.loads(item.get("sources") or "[]") if isinstance(item.get("sources"),str) else item.get("sources",[])
        except ValueError:
            sources = []
        return {"answer":item["answer"], "mode":"memory", "verified":bool(item.get("verified",False)),
                "sources":sources}
    if not body.allow_web:
        return {"answer":"این موضوع در حافظه پیدا نشد و اجازهٔ جست‌وجوی وب هم فعال نیست.",
                "mode":"not_found","sources":[]}
    results, diagnostics = search_web(body.message)
    if not results:
        detail = "؛ ".join(diagnostics["errors"][:3]) or "هیچ نتیجه‌ای از موتورهای جست‌وجو دریافت نشد."
        return {"answer":"فعلاً نتوانستم از وب نتیجه بگیرم. احتمال دارد دسترسی شبکه یا DNS هاست محدود باشد.\n\nجزئیات: " + detail,
                "mode":"search_error","sources":[],"saved":False,"diagnostics":diagnostics}
    answer = make_research_answer(results)
    if not answer:
        return {"answer":"موتور جست‌وجو نتیجه داد، اما متن قابل‌استفاده‌ای پیدا نشد. چیزی ذخیره نکردم.",
                "mode":"empty_content","sources":results,"saved":False,"diagnostics":diagnostics}
    saved = save_knowledge(body.message, answer, list(tokens(body.message))[:20],
                           [x["url"] for x in results], verified=False)
    return {"answer":answer,"mode":"web_research_unverified","sources":results,
            "saved":True,"save_status":saved,"diagnostics":diagnostics,
            "notice":"این یافته ذخیره شده اما هنوز تأیید نشده است."}

@app.post("/api/research")
def research(body: ResearchInput, authorization: Optional[str] = Header(default=None)):
    require_admin(authorization)
    results, diagnostics = search_web(body.query)
    if not results:
        raise HTTPException(502, {"message":"جست‌وجو ناموفق بود؛ چیزی ذخیره نشد.","diagnostics":diagnostics})
    answer = make_research_answer(results)
    if not answer:
        raise HTTPException(502, "نتیجهٔ قابل‌استفاده‌ای برای ذخیره پیدا نشد.")
    saved = save_knowledge(body.query, answer, list(tokens(body.query))[:20],
                           [x["url"] for x in results], verified=False)
    return {"answer":answer,"results":results,"saved":True,"verified":False,
            "save_status":saved,"diagnostics":diagnostics}

@app.post("/api/teach")
def teach(body: LearnInput, authorization: Optional[str] = Header(default=None)):
    require_admin(authorization)
    result = save_knowledge(body.question, body.answer, body.keywords, body.sources, body.verified)
    return {"ok":True,"saved":True,"verified":body.verified,"save_status":result}

@app.get("/api/skills")
def skills():
    return {"skills":[
        {"name":"multi_backend_web_search","status":"enabled","description":"تلاش جداگانه با چند موتور جست‌وجو"},
        {"name":"long_term_memory","status":"enabled","description":"SQLite و Supabase"},
        {"name":"reviewed_knowledge","status":"enabled","description":"تفکیک دانش تأییدشده و تأییدنشده"},
        {"name":"python_syntax_check","status":"enabled","description":"بررسی نحو پایتون بدون اجرای کد"}
    ]}

@app.post("/api/check-code")
def check_code(body: dict):
    code = str(body.get("code",""))
    if len(code) > 12000:
        raise HTTPException(413, "Code too long")
    return safe_code_check(code)

@app.get("/api/memory")
def memory_list(authorization: Optional[str] = Header(default=None), limit:int=30):
    require_admin(authorization)
    return {"items":get_knowledge(min(max(limit,1),100))}

@app.get("/docs-link")
def docs_link():
    return {"docs":"/docs","health":"/health"}

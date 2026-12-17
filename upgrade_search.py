from pathlib import Path
import re

app_path, req_path = Path("app.py"), Path("requirements.txt")
if not app_path.exists() or not req_path.exists():
    raise SystemExit("app.py or requirements.txt missing from repository root.")

app = app_path.read_text(encoding="utf-8")
if "from search_engine import search_web" in app and 'VERSION = "0.5.0"' in app:
    print("Search v0.5 already applied.")
    raise SystemExit(0)

app = app.replace("from ddgs import DDGS\n", "from search_engine import search_web\n")
app = re.sub(r"^SEARCH_BACKENDS\s*=.*\n", "", app, flags=re.M)
app = app.replace('VERSION = "0.4.1"', 'VERSION = "0.5.0"')

new_memory = '''def find_memory(question):
    # Exact learned answers and reviewed knowledge only; ignore raw web dumps.
    qn = normalize(question).strip(" ؟?!.,،")
    q = tokens(qn)
    if not q:
        return None
    best, best_score = None, 0.0
    for item in get_knowledge():
        stored_q = normalize(item.get("question", "")).strip(" ؟?!.,،")
        verified = item.get("verified") in (True, 1, "true")
        answer_text = normalize(item.get("answer", ""))
        if not verified and "نتیجهٔ اولیهٔ جست‌وجوی وب" in answer_text:
            continue
        try:
            kw = item.get("keywords", "[]")
            kw = json.loads(kw) if isinstance(kw, str) else kw
        except (ValueError, TypeError):
            kw = []
        hay = tokens(stored_q + " " + " ".join(kw))
        overlap = len(q & hay) / max(1, len(q))
        score = 1.0 if stored_q == qn else overlap
        if verified:
            score += 0.12
        if score > best_score:
            best, best_score = item, score
    return best if best and best_score >= 0.78 else None

'''

app, count = re.subn(r"def find_memory\(question\):.*?(?=def extract_page\(url\):)",
                     new_memory, app, count=1, flags=re.S)
if count != 1:
    raise SystemExit("Could not safely locate find_memory() in app.py; no changes made.")

app = app.replace('"search_backends":list(SEARCH_BACKENDS)',
                  '"search_backends":["DDGS multi-engine"], "search_features":["query expansion","relevance ranking","deduplication","source diversity"]')
app = app.replace('{"name":"multi_backend_web_search","status":"enabled","description":"تلاش جداگانه با چند موتور جست‌وجو"}',
                  '{"name":"ranked_multi_engine_search","status":"enabled","description":"جست‌وجوی چندموتوره، گسترش عبارت، رتبه‌بندی ارتباط و حذف نتایج تکراری"}')
if "from search_engine import search_web" not in app:
    raise SystemExit("Search import patch failed; no changes made.")

req = req_path.read_text(encoding="utf-8")
req = req.replace("ddgs>=9.0.0,<10.0.0","ddgs>=9.5.0,<10.0.0")
app_path.write_text(app,encoding="utf-8")
req_path.write_text(req,encoding="utf-8")
print("KAREN AI search v0.5 applied.")

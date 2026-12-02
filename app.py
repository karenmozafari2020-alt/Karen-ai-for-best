import os
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.model import TinyLanguageModel
from memory.store import MemoryStore
from memory.supabase_store import SupabaseKnowledgeStore, SupabaseUnavailable

APP_NAME = "KAREN AI"
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
TOKEN = os.getenv("KAREN_API_TOKEN", "")

app = FastAPI(title=APP_NAME, version="0.3.0",
              description="KAREN AI with Supabase-backed teachable knowledge")

app.mount("/static", StaticFiles(directory="web"), name="static")

model = TinyLanguageModel(DATA_DIR / "corpus.txt")
memory = MemoryStore(DATA_DIR / "memory.sqlite3")
knowledge = SupabaseKnowledgeStore(
    os.getenv("SUPABASE_URL", ""),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
)


def require_token(authorization: str | None):
    if not TOKEN:
        raise HTTPException(503, "KAREN_API_TOKEN is not configured on the server.")
    if authorization != f"Bearer {TOKEN}":
        raise HTTPException(401, "Invalid admin token.")


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=5000)


class TeachInput(BaseModel):
    trigger: str = Field(min_length=2, max_length=1000)
    answer: str = Field(min_length=2, max_length=30000)
    keywords: list[str] = Field(default_factory=list, max_length=30)


class LearnInput(BaseModel):
    text: str = Field(min_length=20, max_length=20000)
    source: str = Field(default="admin", max_length=100)


@app.get("/", response_class=HTMLResponse)
def index():
    return Path("web/index.html").read_text(encoding="utf-8")


@app.get("/admin", response_class=HTMLResponse)
def admin():
    return Path("web/admin.html").read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {
        "ok": True,
        "name": APP_NAME,
        "version": "0.3.0",
        "model": model.name,
        "training_characters": model.character_count,
        "supabase_configured": knowledge.configured,
    }


@app.get("/api/status")
def status():
    return {
        "name": APP_NAME,
        "model": model.name,
        "training_characters": model.character_count,
        "memory_items": memory.count(),
        "supabase_configured": knowledge.configured,
    }


@app.post("/api/chat")
def chat(body: ChatInput):
    memory.add("user", body.message)
    try:
        skill = knowledge.find_best(body.message)
    except SupabaseUnavailable as exc:
        raise HTTPException(503, str(exc))

    if skill:
        answer = skill["answer_text"]
        source = "learned_skill"
    else:
        context = memory.search(body.message, limit=3)
        answer = model.generate(body.message, context=context, max_chars=700)
        source = "experimental_model"

    memory.add("assistant", answer)
    return {
        "answer": answer,
        "model": model.name,
        "source": source,
        "notice": (
            "پاسخ از آموزش ذخیره‌شده بازیابی شد."
            if source == "learned_skill"
            else "برای این موضوع هنوز مهارت دقیقی آموزش داده نشده است."
        ),
    }


@app.post("/api/teach")
def teach(body: TeachInput, authorization: str | None = Header(default=None)):
    require_token(authorization)
    try:
        item = knowledge.add(
            trigger=body.trigger,
            answer=body.answer,
            keywords=body.keywords,
        )
    except SupabaseUnavailable as exc:
        raise HTTPException(503, str(exc))
    return {"ok": True, "skill": item}


@app.get("/api/skills")
def skills(authorization: str | None = Header(default=None), limit: int = 50):
    require_token(authorization)
    try:
        items = knowledge.latest(min(max(limit, 1), 100))
    except SupabaseUnavailable as exc:
        raise HTTPException(503, str(exc))
    return {"items": items}


@app.post("/api/learn")
def learn(body: LearnInput, authorization: str | None = Header(default=None)):
    require_token(authorization)
    added = model.learn(body.text)
    memory.add("knowledge", body.text, source=body.source)
    return {
        "ok": True,
        "added_characters": added,
        "training_characters": model.character_count,
        "note": "این متن به مدل آزمایشی محلی اضافه شد؛ مهارت قابل بازیابی را از /api/teach ذخیره کن.",
    }


@app.get("/api/memory")
def memory_list(authorization: str | None = Header(default=None), limit: int = 20):
    require_token(authorization)
    return {"items": memory.latest(min(max(limit, 1), 100))}


@app.get("/docs-link")
def docs_link():
    return {"docs": "/docs", "health": "/health", "admin": "/admin"}

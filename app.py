import os
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.model import TinyLanguageModel
from memory.store import MemoryStore

APP_NAME = "KAREN AI"
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
TOKEN = os.getenv("KAREN_API_TOKEN", "")

app = FastAPI(title=APP_NAME, version="0.2.0",
              description="Independent experimental AI project")

# Serve CSS and JavaScript from the web directory.
app.mount("/static", StaticFiles(directory="web"), name="static")

model = TinyLanguageModel(DATA_DIR / "corpus.txt")
memory = MemoryStore(DATA_DIR / "memory.sqlite3")


def require_token(authorization: str | None):
    if not TOKEN:
        raise HTTPException(503, "Server admin token is not configured.")
    if authorization != f"Bearer {TOKEN}":
        raise HTTPException(401, "Unauthorized")


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=3000)


class LearnInput(BaseModel):
    text: str = Field(min_length=20, max_length=20000)
    source: str = Field(default="admin", max_length=100)


@app.get("/", response_class=HTMLResponse)
def index():
    return Path("web/index.html").read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {"ok": True, "name": APP_NAME, "version": "0.2.0",
            "model": model.name, "training_characters": model.character_count}


@app.get("/api/status")
def status():
    return {"name": APP_NAME, "model": model.name,
            "training_characters": model.character_count,
            "memory_items": memory.count()}


@app.post("/api/chat")
def chat(body: ChatInput):
    context = memory.search(body.message, limit=3)
    answer = model.generate(body.message, context=context, max_chars=700)
    memory.add("user", body.message)
    memory.add("assistant", answer)
    return {"answer": answer, "model": model.name,
            "notice": "Experimental small model; answers may be inaccurate."}


@app.post("/api/learn")
def learn(body: LearnInput, authorization: str | None = Header(default=None)):
    require_token(authorization)
    added = model.learn(body.text)
    memory.add("knowledge", body.text, source=body.source)
    return {"ok": True, "added_characters": added,
            "training_characters": model.character_count}


@app.get("/api/memory")
def memory_list(authorization: str | None = Header(default=None), limit: int = 20):
    require_token(authorization)
    return {"items": memory.latest(min(max(limit, 1), 100))}


@app.get("/docs-link")
def docs_link():
    return {"docs": "/docs", "health": "/health"}


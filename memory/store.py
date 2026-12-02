import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class MemoryStore:
    """Local conversation log/cache. Long-term reusable skills live in Supabase."""

    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,
                content TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'chat',
                created_at TEXT NOT NULL
            )""")

    def add(self, kind, content, source="chat"):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO memories(kind,content,source,created_at) VALUES(?,?,?,?)",
                (kind, content[:20000], source[:100],
                 datetime.now(timezone.utc).isoformat()),
            )

    def search(self, query, limit=3):
        words = [w for w in query.split() if len(w) >= 3][:6]
        if not words:
            return []
        where = " OR ".join(["content LIKE ?"] * len(words))
        args = [f"%{w}%" for w in words]
        with sqlite3.connect(self.path) as db:
            rows = db.execute(
                f"SELECT content FROM memories WHERE {where} ORDER BY id DESC LIMIT ?",
                (*args, limit),
            ).fetchall()
        return [r[0] for r in rows]

    def latest(self, limit=20):
        with sqlite3.connect(self.path) as db:
            rows = db.execute(
                "SELECT id,kind,content,source,created_at FROM memories ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            dict(id=r[0], kind=r[1], content=r[2], source=r[3], created_at=r[4])
            for r in rows
        ]

    def count(self):
        with sqlite3.connect(self.path) as db:
            return db.execute("SELECT COUNT(*) FROM memories").fetchone()[0]

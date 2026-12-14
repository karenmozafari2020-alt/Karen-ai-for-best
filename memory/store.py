import sqlite3
from pathlib import Path

class MemoryStore:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL, content TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'chat',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")

    def add(self, kind, content, source="chat"):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO memories(kind,content,source) VALUES(?,?,?)",
                (kind[:80], content[:20000], source[:100])
            )

    def latest(self, limit=20):
        with sqlite3.connect(self.path) as db:
            rows = db.execute(
                "SELECT id,kind,content,source,created_at FROM memories ORDER BY id DESC LIMIT ?",
                (max(1, min(int(limit), 100)),)
            ).fetchall()
        return [dict(id=r[0], kind=r[1], content=r[2], source=r[3], created_at=r[4]) for r in rows]

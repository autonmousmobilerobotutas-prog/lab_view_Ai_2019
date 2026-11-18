"""Bounded local transcript persistence; stored text is never executed."""
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


@dataclass(frozen=True)
class SessionSummary:
    id: str
    title: str
    created_at: str
    updated_at: str

@dataclass(frozen=True)
class SessionMessage:
    role: str
    text: str
    created_at: str

class SessionStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version not in (0, 1):
                raise ValueError('Unsupported history database version')
            db.execute('CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS messages (sequence INTEGER PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id), role TEXT NOT NULL, text TEXT NOT NULL, created_at TEXT NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS message_session ON messages(session_id, sequence)')
            db.execute('PRAGMA user_version=1')

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute('PRAGMA foreign_keys=ON')
            with db:
                yield db
        finally:
            db.close()

    def create_session(self, title):
        if not isinstance(title, str) or not title.strip() or len(title) > 200:
            raise ValueError('Title must contain 1–200 characters')
        ident, now = str(uuid4()), datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute('INSERT INTO sessions VALUES (?,?,?,?)', (ident, title.strip(), now, now))
        return ident

    def list_sessions(self, limit=50):
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError('Limit must be 1–1000')
        with self._connect() as db:
            return tuple(SessionSummary(*row) for row in db.execute('SELECT id,title,created_at,updated_at FROM sessions ORDER BY updated_at DESC, rowid DESC LIMIT ?', (limit,)))

    def append_message(self, session_id, role, text):
        if role not in ('user', 'assistant', 'system') or not isinstance(text, str) or not text.strip() or len(text) > 65536:
            raise ValueError('Invalid message role or text (maximum 65536 characters)')
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            if not db.execute('SELECT 1 FROM sessions WHERE id=?', (session_id,)).fetchone():
                raise ValueError('Unknown session')
            db.execute('INSERT INTO messages(session_id,role,text,created_at) VALUES (?,?,?,?)', (session_id, role, text, now))
            db.execute('UPDATE sessions SET updated_at=? WHERE id=?', (now, session_id))

    def messages(self, session_id):
        with self._connect() as db:
            if not db.execute('SELECT 1 FROM sessions WHERE id=?', (session_id,)).fetchone():
                raise ValueError('Unknown session')
            return tuple(SessionMessage(*row) for row in db.execute('SELECT role,text,created_at FROM messages WHERE session_id=? ORDER BY sequence', (session_id,)))

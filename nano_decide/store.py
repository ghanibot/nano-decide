"""SQLite decision queue."""
from __future__ import annotations
import json, os, sqlite3, threading
from datetime import datetime
from typing import List, Optional

_DDL = """
CREATE TABLE IF NOT EXISTS decisions (
    id          TEXT PRIMARY KEY,
    agent_id    TEXT NOT NULL,
    question    TEXT NOT NULL,
    context     TEXT NOT NULL DEFAULT '{}',
    options     TEXT NOT NULL DEFAULT '[]',
    default_choice TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'pending',
    choice      TEXT NOT NULL DEFAULT '',
    reason      TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    decided_at  TEXT,
    timeout_secs INTEGER NOT NULL DEFAULT 3600
);
CREATE INDEX IF NOT EXISTS idx_status ON decisions(status);
CREATE INDEX IF NOT EXISTS idx_agent  ON decisions(agent_id);
"""

class DecisionStore:
    def __init__(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._path = path
        self._local = threading.local()
        self._init()

    def _conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, "conn"):
            self._local.conn = sqlite3.connect(self._path, check_same_thread=False)
            self._local.conn.row_factory = sqlite3.Row
            self._local.conn.execute("PRAGMA journal_mode=WAL")
        return self._local.conn

    def _init(self):
        self._conn().executescript(_DDL)
        self._conn().commit()

    def add(self, id: str, agent_id: str, question: str, context: dict,
            options: list, default_choice: str, timeout_secs: int) -> None:
        self._conn().execute(
            "INSERT OR REPLACE INTO decisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (id, agent_id, question, json.dumps(context), json.dumps(options),
             default_choice, "pending", "", "", datetime.now().isoformat(), None, timeout_secs),
        )
        self._conn().commit()

    def decide(self, id: str, choice: str, reason: str = "") -> None:
        self._conn().execute(
            "UPDATE decisions SET status='decided', choice=?, reason=?, decided_at=? WHERE id=?",
            (choice, reason, datetime.now().isoformat(), id),
        )
        self._conn().commit()

    def reject(self, id: str, reason: str = "") -> None:
        self._conn().execute(
            "UPDATE decisions SET status='rejected', choice='__rejected__', reason=?, decided_at=? WHERE id=?",
            (reason, datetime.now().isoformat(), id),
        )
        self._conn().commit()

    def get(self, id: str) -> Optional[dict]:
        row = self._conn().execute("SELECT * FROM decisions WHERE id=?", (id,)).fetchone()
        return dict(row) if row else None

    def list_pending(self) -> List[dict]:
        rows = self._conn().execute(
            "SELECT * FROM decisions WHERE status='pending' ORDER BY created_at"
        ).fetchall()
        return [dict(r) for r in rows]

    def list_all(self, limit: int = 50) -> List[dict]:
        rows = self._conn().execute(
            "SELECT * FROM decisions ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    def expire_timeouts(self) -> int:
        """Mark timed-out decisions with default choice. Returns count expired."""
        now = datetime.now()
        rows = self._conn().execute(
            "SELECT id, default_choice, created_at, timeout_secs FROM decisions WHERE status='pending'"
        ).fetchall()
        expired = 0
        for row in rows:
            created = datetime.fromisoformat(row["created_at"])
            elapsed = (now - created).total_seconds()
            if elapsed > row["timeout_secs"]:
                self._conn().execute(
                    "UPDATE decisions SET status='timeout', choice=?, decided_at=? WHERE id=?",
                    (row["default_choice"], now.isoformat(), row["id"]),
                )
                expired += 1
        if expired:
            self._conn().commit()
        return expired

"""SQLite persistence: runs, records (with status) and an event log per record."""
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

JSON_FIELDS = {"flags", "flagged_segments", "cls_breakdown", "handoff", "reply_breakdown", "passages",
               "statements", "thresholds", "classification_weights", "reply_weights", "knowledge_base", "detail"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  run_id INTEGER PRIMARY KEY AUTOINCREMENT, batch_name TEXT, batch_path TEXT, batch_sha256 TEXT,
  batch_rows INTEGER, knowledge_base TEXT, model TEXT, thresholds TEXT, classification_weights TEXT,
  reply_weights TEXT, started_at TEXT, finished_at TEXT);
CREATE TABLE IF NOT EXISTS records (
  record_id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER, request_id TEXT, "group" TEXT,
  subject TEXT, description TEXT, status TEXT, type TEXT, type_source TEXT, reason TEXT, evidence TEXT,
  evidence_verified INTEGER, flags TEXT, flagged_segments TEXT, cls_score INTEGER, cls_breakdown TEXT,
  path TEXT DEFAULT 'none', hold_reason TEXT, handoff TEXT, statements TEXT, reply_text TEXT,
  reply_source TEXT, reply_score INTEGER, reply_breakdown TEXT, passages TEXT, closed_reason TEXT,
  created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS events (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT, record_id INTEGER, at TEXT, actor TEXT, action TEXT,
  detail TEXT);
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


class Store:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # ---- helpers
    @staticmethod
    def _enc(k, v):
        return json.dumps(v) if k in JSON_FIELDS and v is not None else v

    @staticmethod
    def _dec(row) -> Dict[str, Any]:
        d = dict(row)
        for k in JSON_FIELDS & d.keys():
            if d[k] is not None:
                d[k] = json.loads(d[k])
        if "flags" in d and d["flags"] is None:
            d["flags"] = []
        if "passages" in d and d["passages"] is None:
            d["passages"] = []
        if "evidence_verified" in d and d["evidence_verified"] is not None:
            d["evidence_verified"] = bool(d["evidence_verified"])
        return d

    def _insert(self, table, fields):
        cols = ", ".join(f'"{k}"' for k in fields)
        q = f"INSERT INTO {table} ({cols}) VALUES ({', '.join('?' * len(fields))})"
        cur = self.conn.execute(q, [self._enc(k, v) for k, v in fields.items()])
        self.conn.commit()
        return cur.lastrowid

    # ---- runs
    def create_run(self, **fields) -> int:
        fields.setdefault("started_at", now())
        return self._insert("runs", fields)

    def finish_run(self, run_id: int):
        self.conn.execute("UPDATE runs SET finished_at=? WHERE run_id=?", (now(), run_id))
        self.conn.commit()

    def get_run(self, run_id: int) -> Optional[Dict[str, Any]]:
        row = self.conn.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
        return self._dec(row) if row else None

    def list_runs(self) -> List[Dict[str, Any]]:
        return [self._dec(r) for r in self.conn.execute("SELECT * FROM runs ORDER BY run_id DESC")]

    # ---- records
    def add_record(self, **fields) -> int:
        fields.setdefault("status", "received")
        fields["created_at"] = fields["updated_at"] = now()
        return self._insert("records", fields)

    def update_record(self, record_id: int, **fields):
        fields["updated_at"] = now()
        sets = ", ".join(f'"{k}"=?' for k in fields)
        self.conn.execute(f"UPDATE records SET {sets} WHERE record_id=?",
                          [self._enc(k, v) for k, v in fields.items()] + [record_id])
        self.conn.commit()

    def get_record(self, record_id: int) -> Optional[Dict[str, Any]]:
        row = self.conn.execute("SELECT * FROM records WHERE record_id=?", (record_id,)).fetchone()
        return self._dec(row) if row else None

    def list_records(self, run_id: int) -> List[Dict[str, Any]]:
        return [self._dec(r) for r in
                self.conn.execute("SELECT * FROM records WHERE run_id=? ORDER BY record_id", (run_id,))]

    # ---- events
    def add_event(self, record_id: int, action: str, actor: str = "system", detail: Any = None):
        self._insert("events", {"record_id": record_id, "at": now(), "actor": actor, "action": action,
                                "detail": detail})

    def events(self, record_id: int) -> List[Dict[str, Any]]:
        return [self._dec(r) for r in
                self.conn.execute("SELECT * FROM events WHERE record_id=? ORDER BY event_id", (record_id,))]

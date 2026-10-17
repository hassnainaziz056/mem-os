"""SQLite storage for memories and development events (see docs/design.md)."""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

MEMORY_TYPES = {"decision", "task", "requirement", "error", "state_note"}
CONFIDENCE = {"confirmed", "likely", "needs_review"}
EVENT_KINDS = {"file_change", "commit", "branch_switch"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    type          TEXT NOT NULL,
    content       TEXT NOT NULL,
    source        TEXT NOT NULL,
    confidence    TEXT NOT NULL DEFAULT 'confirmed',
    status        TEXT NOT NULL DEFAULT 'active',
    superseded_by INTEGER REFERENCES memories(id),
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT NOT NULL,
    path        TEXT,
    branch      TEXT,
    commit_hash TEXT,
    detail      TEXT,
    created_at  TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, repo_path: str | Path):
        self.repo = Path(repo_path).resolve()
        db_dir = self.repo / ".memos"
        db_dir.mkdir(exist_ok=True)
        # check_same_thread=False: the REST API serves requests from worker threads.
        # Safe because Python's sqlite3 is built in serialized mode (sqlite3.threadsafety == 3).
        self.conn = sqlite3.connect(db_dir / "memos.db", check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    # ---- memories -------------------------------------------------------
    def add_memory(self, type: str, content: str, source: str,
                   confidence: str = "confirmed", supersedes: int | None = None) -> int:
        if type not in MEMORY_TYPES:
            raise ValueError(f"type must be one of {sorted(MEMORY_TYPES)}")
        if confidence not in CONFIDENCE:
            raise ValueError(f"confidence must be one of {sorted(CONFIDENCE)}")
        now = _now()
        cur = self.conn.execute(
            "INSERT INTO memories (type, content, source, confidence, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (type, content, source, confidence, now, now),
        )
        new_id = cur.lastrowid
        if supersedes is not None:
            self.supersede(supersedes, new_id)
        self.conn.commit()
        return new_id

    def supersede(self, old_id: int, new_id: int) -> None:
        """Keep the old memory as history but mark it no longer current."""
        self.conn.execute(
            "UPDATE memories SET status='superseded', superseded_by=?, updated_at=? WHERE id=?",
            (new_id, _now(), old_id),
        )
        self.conn.commit()

    def update_memory(self, id: int, content: str | None = None, status: str | None = None) -> None:
        row = self.get_memory(id)
        if row is None:
            raise KeyError(f"memory {id} not found")
        self.conn.execute(
            "UPDATE memories SET content=?, status=?, updated_at=? WHERE id=?",
            (content or row["content"], status or row["status"], _now(), id),
        )
        self.conn.commit()

    def get_memory(self, id: int) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM memories WHERE id=?", (id,)).fetchone()

    def set_confidence(self, id: int, confidence: str) -> None:
        # Minimal version added by Hasnain for the review tools (Day 4); Hammad owns the review rules.
        if confidence not in CONFIDENCE:
            raise ValueError(f"confidence must be one of {sorted(CONFIDENCE)}")
        self.conn.execute(
            "UPDATE memories SET confidence=?, updated_at=? WHERE id=?", (confidence, _now(), id)
        )
        self.conn.commit()

    def list_memories(self, type: str | None = None, status: str | None = "active",
                      confidence: str | None = None) -> list[sqlite3.Row]:
        sql, args = "SELECT * FROM memories WHERE 1=1", []
        if type:
            sql += " AND type=?"; args.append(type)
        if status:
            sql += " AND status=?"; args.append(status)
        if confidence:
            sql += " AND confidence=?"; args.append(confidence)
        return self.conn.execute(sql + " ORDER BY created_at DESC, id DESC", args).fetchall()

    def search(self, query: str, limit: int = 10) -> list[sqlite3.Row]:
        """Keyword search over active memories. To be replaced by embeddings (retrieval/)."""
        words = [w for w in query.lower().split() if len(w) > 2]
        rows = self.list_memories()
        scored = [(sum(w in r["content"].lower() for w in words), r) for r in rows]
        return [r for s, r in sorted(scored, key=lambda x: -x[0]) if s > 0][:limit]

    # ---- events ---------------------------------------------------------
    def add_event(self, kind: str, path: str | None = None, branch: str | None = None,
                  commit_hash: str | None = None, detail: str | None = None) -> int:
        if kind not in EVENT_KINDS:
            raise ValueError(f"kind must be one of {sorted(EVENT_KINDS)}")
        cur = self.conn.execute(
            "INSERT INTO events (kind, path, branch, commit_hash, detail, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (kind, path, branch, commit_hash, detail, _now()),
        )
        self.conn.commit()
        return cur.lastrowid

    def recent_events(self, limit: int = 20) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM events ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)
        ).fetchall()

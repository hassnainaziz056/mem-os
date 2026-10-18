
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
        self.conn = sqlite3.connect(db_dir / "memos.db")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

        # The index is loaded only when semantic search is first used.
        self._semantic_index = None

    def _get_semantic_index(self):
        """Create the semantic index lazily."""
        if self._semantic_index is None:
            from memos.retrieval.index import SemanticIndex

            self._semantic_index = SemanticIndex(self)

        return self._semantic_index

    # ---- memories -------------------------------------------------------
    def add_memory(
        self,
        type: str,
        content: str,
        source: str,
        confidence: str = "confirmed",
        supersedes: int | None = None,
    ) -> int:
        if type not in MEMORY_TYPES:
            raise ValueError(f"type must be one of {sorted(MEMORY_TYPES)}")
        if confidence not in CONFIDENCE:
            raise ValueError(f"confidence must be one of {sorted(CONFIDENCE)}")

        now = _now()
        cur = self.conn.execute(
            "INSERT INTO memories "
            "(type, content, source, confidence, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (type, content, source, confidence, now, now),
        )
        new_id = cur.lastrowid

        if supersedes is not None:
            self.supersede(supersedes, new_id)

        self.conn.commit()

        if self._semantic_index is not None:
            self._semantic_index.add_memory(new_id)

        return new_id

    def supersede(self, old_id: int, new_id: int) -> None:
        """Keep old memory as history but mark it no longer current."""
        self.conn.execute(
            "UPDATE memories "
            "SET status='superseded', superseded_by=?, updated_at=? "
            "WHERE id=?",
            (new_id, _now(), old_id),
        )
        self.conn.commit()

    def update_memory(
        self,
        id: int,
        content: str | None = None,
        status: str | None = None,
    ) -> None:
        row = self.get_memory(id)

        if row is None:
            raise KeyError(f"memory {id} not found")

        new_content = content if content is not None else row["content"]
        new_status = status if status is not None else row["status"]

        self.conn.execute(
            "UPDATE memories SET content=?, status=?, updated_at=? WHERE id=?",
            (new_content, new_status, _now(), id),
        )
        self.conn.commit()

        # Rebuild if indexed content or status may have changed.
        if self._semantic_index is not None:
            self._semantic_index.rebuild()

    def get_memory(self, id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM memories WHERE id=?", (id,)
        ).fetchone()

    def list_memories(
        self,
        type: str | None = None,
        status: str | None = "active",
    ) -> list[sqlite3.Row]:
        sql, args = "SELECT * FROM memories WHERE 1=1", []

        if type:
            sql += " AND type=?"
            args.append(type)

        if status:
            sql += " AND status=?"
            args.append(status)

        return self.conn.execute(
            sql + " ORDER BY created_at DESC, id DESC", args
        ).fetchall()


    def list_pending_reviews(self):
        """Return active memories waiting for review."""
        return self.conn.execute(
            """
            SELECT * FROM memories
            WHERE confidence = 'needs_review'
              AND status = 'active'
            ORDER BY created_at DESC, id DESC
            """
        ).fetchall()

    def approve_memory(self, id: int) -> None:
        """Confirm a memory that has passed review."""
        row = self.get_memory(id)

        if row is None:
            raise KeyError(f"memory {id} not found")

        if row["status"] != "active":
            raise ValueError("Only active memories can be approved")

        self.conn.execute(
            """
            UPDATE memories
            SET confidence = 'confirmed', updated_at = ?
            WHERE id = ?
            """,
            (_now(), id),
        )
        self.conn.commit()

    def reject_memory(self, id: int) -> None:
        """Remove a rejected memory from active retrieval."""
        row = self.get_memory(id)

        if row is None:
            raise KeyError(f"memory {id} not found")

        if row["status"] != "active":
            raise ValueError("Only active memories can be rejected")

        self.conn.execute(
            """
            UPDATE memories
            SET status = 'superseded', updated_at = ?
            WHERE id = ?
            """,
            (_now(), id),
        )
        self.conn.commit()

        if self._semantic_index is not None:
            self._semantic_index.rebuild()


    def search(self, query: str, limit: int = 10) -> list[sqlite3.Row]:
        """Search active memories using semantic similarity."""
        if not query or not query.strip():
            raise ValueError("Query cannot be empty")

        if limit <= 0:
            return []

        return self._get_semantic_index().search(query, limit)

    # ---- events ---------------------------------------------------------
    def add_event(
        self,
        kind: str,
        path: str | None = None,
        branch: str | None = None,
        commit_hash: str | None = None,
        detail: str | None = None,
    ) -> int:
        if kind not in EVENT_KINDS:
            raise ValueError(f"kind must be one of {sorted(EVENT_KINDS)}")

        cur = self.conn.execute(
            "INSERT INTO events "
            "(kind, path, branch, commit_hash, detail, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (kind, path, branch, commit_hash, detail, _now()),
        )
        self.conn.commit()
        return cur.lastrowid

    def recent_events(self, limit: int = 20) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM events ORDER BY created_at DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()

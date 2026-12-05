
"""SQLite storage for memories and development events (see docs/design.md)."""

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

MEMORY_TYPES = {"decision", "task", "requirement", "error", "state_note"}
CONFIDENCE = {"confirmed", "likely", "needs_review"}
EVENT_KINDS = {"file_change", "commit", "branch_switch", "push"}  # push: path = online ref, e.g. origin/main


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


class _Result:
    """A query's rows, already fetched, so no cursor is shared between threads."""

    def __init__(self, cur: sqlite3.Cursor):
        self._rows = cur.fetchall()
        self.lastrowid = cur.lastrowid
        self.rowcount = cur.rowcount

    def fetchall(self) -> list:
        return self._rows

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def __iter__(self):
        return iter(self._rows)


class _LockedConnection:
    """One SQLite connection used by several threads (the REST API's workers), one statement at a time.

    Sharing a connection without this let two requests run at once and fail with
    `sqlite3.InterfaceError: bad parameter or other API misuse` (seen with the dashboard's parallel calls).
    Each execute runs and fetches its rows under the lock.
    """

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn
        self._lock = threading.RLock()

    def execute(self, sql: str, params=()) -> _Result:
        with self._lock:
            return _Result(self._conn.execute(sql, params))

    def executescript(self, script: str) -> None:
        with self._lock:
            self._conn.executescript(script)

    def commit(self) -> None:
        with self._lock:
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()


class Store:
    def __init__(self, repo_path: str | Path):
        self.repo = Path(repo_path).resolve()
        db_dir = self.repo / ".memos"
        db_dir.mkdir(exist_ok=True)
        # check_same_thread=False: the REST API serves requests from worker threads; _LockedConnection
        # makes them take turns, because concurrent statements on one connection are not safe.
        raw = sqlite3.connect(db_dir / "memos.db", check_same_thread=False)
        raw.row_factory = sqlite3.Row
        self.conn = _LockedConnection(raw)
        self.conn.executescript(SCHEMA)

        # The index is loaded only when semantic search is first used.
        self._semantic_index = None

    def _commit(self) -> None:
        """Save, then ask for this project's Obsidian vault to be refreshed (see memos/export/autovault.py)."""
        self.conn.commit()
        from memos.export import autovault  # imported here: autovault itself uses Store
        autovault.schedule(self.repo)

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
        confidence: str | None = None,
        supersedes: int | None = None,
    ) -> int:

        if type not in MEMORY_TYPES:
            raise ValueError(f"type must be one of {sorted(MEMORY_TYPES)}")

        # Automatically set confidence based on the memory source
        if confidence is None:
            confidence = (
                "confirmed"
                if source.strip().lower() == "developer"
                else "likely"
            )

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

        self._commit()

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
        self._commit()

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
        self._commit()

        # Rebuild if indexed content or status may have changed.
        if self._semantic_index is not None:
            self._semantic_index.rebuild()

    def get_memory(self, id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM memories WHERE id=?", (id,)
        ).fetchone()

    def set_confidence(self, id: int, confidence: str) -> None:
        # Minimal version added by Hasnain for the review tools (Day 4); Hammad owns the review rules.
        if confidence not in CONFIDENCE:
            raise ValueError(f"confidence must be one of {sorted(CONFIDENCE)}")
        self.conn.execute(
            "UPDATE memories SET confidence=?, updated_at=? WHERE id=?", (confidence, _now(), id)
        )
        self._commit()

    def list_memories(self, type: str | None = None, status: str | None = "active",
                      confidence: str | None = None) -> list[sqlite3.Row]:
        sql, args = "SELECT * FROM memories WHERE 1=1", []

        if type:
            sql += " AND type=?"
            args.append(type)

        if status:
            sql += " AND status=?"; args.append(status)
        if confidence:
            sql += " AND confidence=?"; args.append(confidence)
        return self.conn.execute(sql + " ORDER BY created_at DESC, id DESC", args).fetchall()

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
        self._commit()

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
        self._commit()

        if self._semantic_index is not None:
            self._semantic_index.rebuild()


    def search(self, query: str, limit: int = 10) -> list[sqlite3.Row]:
        """Search active memories using similarity and recency."""
        if not query or not query.strip():
            raise ValueError("Query cannot be empty")

        if limit <= 0:
            return []

        try:
            index = self._get_semantic_index()
        except (ImportError, OSError):  # embeddings unavailable (e.g. a DLL blocked by Windows)
            return self._keyword_search(query, limit)

        results = index.search_with_scores(
            query, index.index.ntotal
        )

        now = datetime.now(timezone.utc)
        ranked = []

        for memory, similarity in results:
            created = datetime.fromisoformat(memory["created_at"])
            age_days = max(
                0,
                (now - created).total_seconds() / 86400,
            )

            recency = 1 / (1 + age_days / 30)

            final_score = (0.8 * similarity) + (0.2 * recency)
            ranked.append((final_score, memory))

        ranked.sort(key=lambda item: item[0], reverse=True)

        return [memory for score, memory in ranked[:limit]]



    def _keyword_search(self, query: str, limit: int) -> list[sqlite3.Row]:
        """Fallback when embeddings cannot be loaded: keyword ranking, best first."""
        from memos.retrieval import keyword_rank

        rows = self.list_memories()
        scored = [(s, r) for s, r in zip(keyword_rank(query, rows), rows) if s > 0]
        scored.sort(key=lambda item: item[0], reverse=True)
        return [r for _, r in scored[:limit]]

    def suggest_supersedes(
        self,
        content: str,
        threshold: float = 0.85,
        limit: int = 5,
    ):
        """Suggest older active decisions that a new decision may replace."""
        if not content or not content.strip():
            raise ValueError("Content cannot be empty")

        if not 0 <= threshold <= 1:
            raise ValueError("Threshold must be between 0 and 1")

        if limit <= 0:
            return []

        index = self._get_semantic_index()
        results = index.search_with_scores(content, index.index.ntotal)

        suggestions = [
            (memory, similarity)
            for memory, similarity in results
            if memory["type"] == "decision"
            and similarity >= threshold
        ]

        suggestions.sort(key=lambda item: item[1], reverse=True)

        return suggestions[:limit]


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
        self._commit()
        return cur.lastrowid

    def recent_events(self, limit: int = 20) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM events ORDER BY created_at DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()

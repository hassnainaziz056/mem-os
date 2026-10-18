import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class Task:
    id: int
    title: str
    done: bool
    created_at: str


def _from_row(row) -> Task | None:
    return Task(row["id"], row["title"], bool(row["done"]), row["created_at"]) if row else None


def create_task(conn: sqlite3.Connection, title: str) -> Task:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cur = conn.execute("INSERT INTO tasks (title, created_at) VALUES (?, ?)", (title, now))
    conn.commit()
    return Task(cur.lastrowid, title, False, now)


def list_tasks(conn: sqlite3.Connection, limit: int = -1, offset: int = 0) -> list[Task]:
    rows = conn.execute("SELECT * FROM tasks ORDER BY id LIMIT ? OFFSET ?", (limit, offset))
    return [_from_row(r) for r in rows]


def count_tasks(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]


def get_task(conn: sqlite3.Connection, task_id: int) -> Task | None:
    return _from_row(conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone())


def update_task(conn: sqlite3.Connection, task_id: int, title: str | None = None,
                done: bool | None = None) -> Task | None:
    task = get_task(conn, task_id)
    if task is None:
        return None
    task.title = title if title is not None else task.title
    task.done = done if done is not None else task.done
    conn.execute("UPDATE tasks SET title = ?, done = ? WHERE id = ?", (task.title, int(task.done), task_id))
    conn.commit()
    return task


def delete_task(conn: sqlite3.Connection, task_id: int) -> bool:
    cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    return cur.rowcount > 0

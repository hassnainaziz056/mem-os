import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class Task:
    id: int
    title: str
    done: bool
    due_date: str | None
    created_at: str


def _from_row(row) -> Task | None:
    return Task(row["id"], row["title"], bool(row["done"]), row["due_date"], row["created_at"]) if row else None


def create_task(conn: sqlite3.Connection, title: str, due_date: str | None = None) -> Task:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cur = conn.execute("INSERT INTO tasks (title, due_date, created_at) VALUES (?, ?, ?)", (title, due_date, now))
    conn.commit()
    return Task(cur.lastrowid, title, False, due_date, now)


def list_tasks(conn: sqlite3.Connection) -> list[Task]:
    return [_from_row(r) for r in conn.execute("SELECT * FROM tasks ORDER BY id")]


def get_task(conn: sqlite3.Connection, task_id: int) -> Task | None:
    return _from_row(conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone())


def update_task(conn: sqlite3.Connection, task_id: int, changes: dict) -> Task | None:
    task = get_task(conn, task_id)
    if task is None:
        return None
    for field in ("title", "done", "due_date"):
        if field in changes:
            setattr(task, field, changes[field])
    conn.execute("UPDATE tasks SET title = ?, done = ?, due_date = ? WHERE id = ?",
                 (task.title, int(task.done), task.due_date, task_id))
    conn.commit()
    return task


def delete_task(conn: sqlite3.Connection, task_id: int) -> bool:
    cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    return cur.rowcount > 0

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class Task:
    id: int
    owner_id: int
    title: str
    done: bool
    created_at: str


def _from_row(row) -> Task | None:
    return Task(row["id"], row["owner_id"], row["title"], bool(row["done"]), row["created_at"]) if row else None


def create_task(conn: sqlite3.Connection, owner_id: int, title: str) -> Task:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cur = conn.execute("INSERT INTO tasks (owner_id, title, created_at) VALUES (?, ?, ?)", (owner_id, title, now))
    conn.commit()
    return Task(cur.lastrowid, owner_id, title, False, now)


def list_tasks(conn: sqlite3.Connection, owner_id: int) -> list[Task]:
    return [_from_row(r) for r in conn.execute("SELECT * FROM tasks WHERE owner_id = ? ORDER BY id", (owner_id,))]


def get_task(conn: sqlite3.Connection, owner_id: int, task_id: int) -> Task | None:
    row = conn.execute("SELECT * FROM tasks WHERE id = ? AND owner_id = ?", (task_id, owner_id)).fetchone()
    return _from_row(row)


def update_task(conn: sqlite3.Connection, owner_id: int, task_id: int, title: str | None = None,
                done: bool | None = None) -> Task | None:
    task = get_task(conn, owner_id, task_id)
    if task is None:
        return None
    task.title = title if title is not None else task.title
    task.done = done if done is not None else task.done
    conn.execute("UPDATE tasks SET title = ?, done = ? WHERE id = ?", (task.title, int(task.done), task_id))
    conn.commit()
    return task


def delete_task(conn: sqlite3.Connection, owner_id: int, task_id: int) -> bool:
    cur = conn.execute("DELETE FROM tasks WHERE id = ? AND owner_id = ?", (task_id, owner_id))
    conn.commit()
    return cur.rowcount > 0

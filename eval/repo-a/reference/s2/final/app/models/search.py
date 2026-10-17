import sqlite3

from app.models.task import Task, _from_row


def search_tasks(conn: sqlite3.Connection, text: str, limit: int, offset: int) -> tuple[list[Task], int]:
    pattern = f"%{text}%"
    rows = conn.execute("SELECT * FROM tasks WHERE title LIKE ? ORDER BY id LIMIT ? OFFSET ?",
                        (pattern, limit, offset))
    total = conn.execute("SELECT COUNT(*) FROM tasks WHERE title LIKE ?", (pattern,)).fetchone()[0]
    return [_from_row(r) for r in rows], total

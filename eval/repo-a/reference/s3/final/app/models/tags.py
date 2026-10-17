import sqlite3


def get_tags(conn: sqlite3.Connection, task_id: int) -> list[str]:
    return [r[0] for r in conn.execute("SELECT tag FROM task_tags WHERE task_id = ? ORDER BY tag", (task_id,))]


def set_tags(conn: sqlite3.Connection, task_id: int, tags: list[str]) -> None:
    conn.execute("DELETE FROM task_tags WHERE task_id = ?", (task_id,))
    conn.executemany("INSERT OR IGNORE INTO task_tags (task_id, tag) VALUES (?, ?)", [(task_id, t) for t in tags])
    conn.commit()


def task_ids_with_tag(conn: sqlite3.Connection, tag: str) -> set[int]:
    return {r[0] for r in conn.execute("SELECT task_id FROM task_tags WHERE tag = ?", (tag,))}

"""Read-only queries over the existing events table (see docs/design.md)."""
import sqlite3

from memos.storage.db import Store


def _normalise_path(path: str) -> str:
    """Match how the observer stores paths: repo-relative, forward slashes."""
    path = path.replace("\\", "/").strip()
    while path.startswith("./"):
        path = path[2:]
    return path.rstrip("/")


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def timeline(store: Store, path: str | None = None, branch: str | None = None,
             limit: int = 20) -> list[sqlite3.Row]:
    """Recent events, newest first.

    path:   a file (exact match) or a folder (everything under it)
    branch: exact branch name
    limit:  maximum number of events (must be positive)
    """
    if limit < 1:
        raise ValueError("limit must be a positive number")
    sql, args = "SELECT * FROM events WHERE 1=1", []
    if path:
        path = _normalise_path(path)
        sql += " AND (path = ? OR path LIKE ? ESCAPE '\\')"
        args += [path, _escape_like(path) + "/%"]
    if branch:
        sql += " AND branch = ?"
        args.append(branch)
    sql += " ORDER BY created_at DESC, id DESC LIMIT ?"
    args.append(limit)
    return store.conn.execute(sql, args).fetchall()


def format_timeline(rows: list[sqlite3.Row]) -> str:
    """One line per event: time, kind, branch, short hash, path or detail."""
    if not rows:
        return "No events found."
    lines = []
    for e in rows:
        what = e["path"] or e["detail"] or ""
        if e["kind"] == "file_change" and e["detail"]:
            what += f" ({e['detail']})"
        lines.append(f"{e['created_at']}  {e['kind']:<13}  {e['branch'] or '-':<16}  "
                     f"{(e['commit_hash'] or '')[:7]:<7}  {what}".rstrip())
    return "\n".join(lines)

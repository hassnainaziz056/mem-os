import hashlib
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

REFRESH_DAYS = 7


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(days=REFRESH_DAYS)).isoformat()
    conn.execute("INSERT INTO refresh_tokens (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
                 (user_id, _hash(token), expires))
    conn.commit()
    return token


def consume(conn: sqlite3.Connection, token: str) -> int | None:
    """Revoke a valid token and return its user id; None if unknown, revoked or expired."""
    row = conn.execute("SELECT * FROM refresh_tokens WHERE token_hash = ?", (_hash(token),)).fetchone()
    if row is None or row["revoked"] or row["expires_at"] < datetime.now(timezone.utc).isoformat():
        return None
    conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE id = ?", (row["id"],))
    conn.commit()
    return row["user_id"]


def revoke(conn: sqlite3.Connection, token: str) -> None:
    conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE token_hash = ?", (_hash(token),))
    conn.commit()

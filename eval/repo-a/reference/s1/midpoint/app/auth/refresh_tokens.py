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

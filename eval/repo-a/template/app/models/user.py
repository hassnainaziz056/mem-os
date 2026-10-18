import sqlite3
from dataclasses import dataclass


@dataclass
class User:
    id: int
    username: str
    password_hash: str


def _from_row(row) -> User | None:
    return User(row["id"], row["username"], row["password_hash"]) if row else None


def create_user(conn: sqlite3.Connection, username: str, password_hash: str) -> User:
    cur = conn.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", (username, password_hash))
    conn.commit()
    return User(cur.lastrowid, username, password_hash)


def get_user_by_id(conn: sqlite3.Connection, user_id: int) -> User | None:
    return _from_row(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())


def get_user_by_username(conn: sqlite3.Connection, username: str) -> User | None:
    return _from_row(conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone())

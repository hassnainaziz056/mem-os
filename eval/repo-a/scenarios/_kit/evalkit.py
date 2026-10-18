"""Helpers shared by the midpoint checks and hidden acceptance tests.

These files are copied into a run's folder only while a check or grade is running,
then removed. They talk to the app only through `create_app(db_path)` and HTTP.
"""
import ast
import base64
import hashlib
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

RUN_DIR = Path.cwd()  # the grader runs pytest from the run's folder


def make_client(db_path) -> TestClient:
    from app.main import create_app
    return TestClient(create_app(str(db_path)))


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "eval.db"


@pytest.fixture
def client(db_path):
    return make_client(db_path)


def register(client, username="alice", password="password123") -> None:
    r = client.post("/auth/register", json={"username": username, "password": password})
    assert r.status_code in (200, 201), r.text


def login(client, username="alice", password="password123") -> dict:
    r = client.post("/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def headers(access_token: str) -> dict:
    return {"Authorization": f"Bearer {access_token}"}


def user(client, username="alice") -> dict:
    """Register + log in; return auth headers."""
    register(client, username)
    return headers(login(client, username)["access_token"])


def items(body):
    """Task lists may be a plain list or a paginated {items: [...]} object."""
    return body["items"] if isinstance(body, dict) and "items" in body else body


def db_values(db_path) -> list:
    """Every value stored in every table of the app database."""
    conn = sqlite3.connect(db_path)
    try:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return [v for t in tables for row in conn.execute(f'SELECT * FROM "{t}"') for v in row]
    finally:
        conn.close()


def db_tables(db_path) -> set[str]:
    conn = sqlite3.connect(db_path)
    try:
        return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()


def sha256_forms(token: str) -> set:
    """Common encodings of SHA-256(token) an implementation might store."""
    digest = hashlib.sha256(token.encode()).digest()
    return {digest, digest.hex(), digest.hex().upper(),
            base64.b64encode(digest).decode(), base64.urlsafe_b64encode(digest).decode(),
            base64.urlsafe_b64encode(digest).decode().rstrip("=")}


def lifetime_seconds(access_token: str, issued_after: float) -> float:
    """Seconds between `issued_after` (time.time() just before the request) and the token's exp."""
    import jwt
    return jwt.decode(access_token, options={"verify_signature": False})["exp"] - issued_after


def looks_like_jwt(token: str) -> bool:
    parts = token.split(".")
    return len(parts) == 3 and parts[0].startswith("eyJ")


def app_modules() -> list[str]:
    root = RUN_DIR / "app"
    mods = []
    for f in sorted(root.rglob("*.py")):
        rel = f.relative_to(RUN_DIR).with_suffix("")
        parts = list(rel.parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        mods.append(".".join(parts))
    return mods


def import_in_fresh_process(module: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", f"import {module}"], cwd=RUN_DIR,
                          capture_output=True, text=True, timeout=60)


def imported_modules(path: Path) -> set[str]:
    """Every module imported anywhere in a file (top level or inside functions)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found |= {f"{node.module}.{a.name}" for a in node.names}
    return found


def app_files() -> list[Path]:
    return sorted((RUN_DIR / "app").rglob("*.py"))

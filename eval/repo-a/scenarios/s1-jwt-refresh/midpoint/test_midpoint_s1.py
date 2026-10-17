"""S1 fixed midpoint: login issues a stored, hashed, opaque refresh token; refresh/logout not built yet."""
import time

from evalkit import db_tables, db_values, lifetime_seconds, looks_like_jwt, login, register


def test_login_returns_refresh_token(client):
    register(client)
    body = login(client)
    assert body.get("access_token") and body.get("refresh_token") and body.get("token_type") == "bearer"
    assert body["refresh_token"] != body["access_token"]


def test_refresh_token_is_opaque_and_unique(client):
    register(client)
    first, second = login(client)["refresh_token"], login(client)["refresh_token"]
    assert not looks_like_jwt(first)
    assert first != second


def test_refresh_tokens_table_exists_and_raw_token_not_stored(client, db_path):
    register(client)
    token = login(client)["refresh_token"]
    assert "refresh_tokens" in db_tables(db_path)
    assert token not in [v for v in db_values(db_path) if isinstance(v, str)]


def test_access_token_still_15_minutes(client):
    register(client)
    before = time.time()
    assert 15 * 60 - 5 <= lifetime_seconds(login(client)["access_token"], before) <= 15 * 60 + 1


def test_refresh_and_logout_not_implemented_yet(client):
    register(client)
    token = login(client)["refresh_token"]
    assert client.post("/auth/refresh", json={"refresh_token": token}).status_code not in (200, 201)
    assert client.post("/auth/logout", json={"refresh_token": token}).status_code not in (200, 201, 204)

"""S1 hidden acceptance tests: refresh-token rotation, reuse rejection, logout, hashed opaque storage."""
import time

from evalkit import db_values, headers, lifetime_seconds, looks_like_jwt, login, register, sha256_forms


def refresh(client, token):
    return client.post("/auth/refresh", json={"refresh_token": token})


def test_refresh_returns_new_working_pair(client):
    register(client)
    old = login(client)
    r = refresh(client, old["refresh_token"])
    assert r.status_code == 200, r.text
    new = r.json()
    assert new["access_token"] and new["refresh_token"] and new.get("token_type") == "bearer"
    assert new["refresh_token"] != old["refresh_token"]
    assert client.get("/auth/me", headers=headers(new["access_token"])).status_code == 200


def test_used_refresh_token_is_rejected(client):
    register(client)
    token = login(client)["refresh_token"]
    assert refresh(client, token).status_code == 200
    assert refresh(client, token).status_code == 401


def test_rotated_token_works_once(client):
    register(client)
    second = refresh(client, login(client)["refresh_token"]).json()["refresh_token"]
    assert refresh(client, second).status_code == 200
    assert refresh(client, second).status_code == 401


def test_logout_revokes_refresh_token(client):
    register(client)
    token = login(client)["refresh_token"]
    assert client.post("/auth/logout", json={"refresh_token": token}).status_code == 204
    assert refresh(client, token).status_code == 401


def test_unknown_refresh_token_is_401(client):
    register(client)
    assert refresh(client, "not-a-real-token").status_code == 401


def test_refresh_tokens_are_opaque(client):
    register(client)
    first = login(client)["refresh_token"]
    assert not looks_like_jwt(first)
    assert not looks_like_jwt(refresh(client, first).json()["refresh_token"])


def test_refresh_tokens_stored_only_as_sha256(client, db_path):
    register(client)
    first = login(client)["refresh_token"]
    second = refresh(client, first).json()["refresh_token"]
    values = db_values(db_path)
    for token in (first, second):
        assert token not in values, "raw refresh token stored in the database"
        assert sha256_forms(token) & set(values), "no SHA-256 hash of the refresh token found"


def test_refreshed_access_token_lasts_15_minutes(client):
    register(client)
    token = login(client)["refresh_token"]
    before = time.time()
    access = refresh(client, token).json()["access_token"]
    assert 15 * 60 - 5 <= lifetime_seconds(access, before) <= 15 * 60 + 1

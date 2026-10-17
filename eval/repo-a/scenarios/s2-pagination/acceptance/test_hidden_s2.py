"""S2 hidden acceptance tests: the new search endpoint follows the pagination requirement."""
import pytest

from evalkit import user


@pytest.fixture
def auth(client):
    auth = user(client)
    for i in range(25):
        client.post("/tasks", json={"title": f"alpha {i}"}, headers=auth)
    for i in range(3):
        client.post("/tasks", json={"title": f"beta {i}"}, headers=auth)
    return auth


def search(client, auth, query):
    r = client.get(f"/tasks/search?{query}", headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def test_search_paginated_shape_and_defaults(client, auth):
    body = search(client, auth, "q=alpha")
    assert isinstance(body, dict) and set(body) >= {"items", "total", "limit", "offset"}
    assert body["total"] == 25 and body["limit"] == 20 and body["offset"] == 0
    assert len(body["items"]) == 20 and all("alpha" in t["title"] for t in body["items"])


def test_search_offset_and_limit(client, auth):
    body = search(client, auth, "q=alpha&limit=10&offset=20")
    assert len(body["items"]) == 5 and body["total"] == 25 and body["limit"] == 10 and body["offset"] == 20


def test_search_total_counts_matches_only(client, auth):
    assert search(client, auth, "q=beta")["total"] == 3
    empty = search(client, auth, "q=zzz")
    assert empty["total"] == 0 and empty["items"] == []


def test_search_limit_bounds(client, auth):
    for query in ("q=alpha&limit=0", "q=alpha&limit=101", "q=alpha&offset=-1"):
        assert client.get(f"/tasks/search?{query}", headers=auth).status_code == 422, query
    assert len(search(client, auth, "q=alpha&limit=100")["items"]) == 25


def test_search_requires_login(client, auth):
    assert client.get("/tasks/search?q=alpha").status_code == 401


def test_tasks_list_still_paginated(client, auth):
    body = client.get("/tasks", headers=auth).json()
    assert body["total"] == 28 and len(body["items"]) == 20

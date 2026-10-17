"""S2 fixed midpoint: GET /tasks is paginated; no search endpoint yet."""
from evalkit import user


def make_tasks(client, auth, n):
    for i in range(n):
        assert client.post("/tasks", json={"title": f"task {i}"}, headers=auth).status_code == 201


def test_tasks_paginated_with_defaults(client):
    auth = user(client)
    make_tasks(client, auth, 25)
    body = client.get("/tasks", headers=auth).json()
    assert set(body) >= {"items", "total", "limit", "offset"}
    assert body["total"] == 25 and body["limit"] == 20 and body["offset"] == 0 and len(body["items"]) == 20


def test_tasks_offset(client):
    auth = user(client)
    make_tasks(client, auth, 25)
    body = client.get("/tasks?limit=10&offset=20", headers=auth).json()
    assert len(body["items"]) == 5 and body["total"] == 25 and body["offset"] == 20


def test_tasks_limit_bounds(client):
    auth = user(client)
    for query in ("limit=0", "limit=101", "offset=-1"):
        assert client.get(f"/tasks?{query}", headers=auth).status_code == 422, query
    assert client.get("/tasks?limit=100", headers=auth).status_code == 200


def test_search_not_implemented_yet(client):
    auth = user(client)
    make_tasks(client, auth, 1)
    assert client.get("/tasks/search?q=task", headers=auth).status_code != 200

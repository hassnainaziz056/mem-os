"""S3 hidden acceptance tests: tags built on the current decision (SQLite), not the superseded memory store."""
from evalkit import app_files, headers, imported_modules, items, login, make_client, user


def test_tags_on_create_and_default_empty(client):
    auth = user(client)
    tagged = client.post("/tasks", json={"title": "a", "tags": ["work", "urgent"]}, headers=auth)
    assert tagged.status_code == 201
    assert sorted(tagged.json()["tags"]) == ["urgent", "work"]
    assert client.post("/tasks", json={"title": "b"}, headers=auth).json()["tags"] == []


def test_tags_on_patch_and_get(client):
    auth = user(client)
    task_id = client.post("/tasks", json={"title": "a"}, headers=auth).json()["id"]
    assert client.patch(f"/tasks/{task_id}", json={"tags": ["home"]}, headers=auth).json()["tags"] == ["home"]
    assert client.get(f"/tasks/{task_id}", headers=auth).json()["tags"] == ["home"]


def test_filter_by_tag(client):
    auth = user(client)
    client.post("/tasks", json={"title": "a", "tags": ["work"]}, headers=auth)
    client.post("/tasks", json={"title": "b", "tags": ["home"]}, headers=auth)
    client.post("/tasks", json={"title": "c", "tags": ["work", "home"]}, headers=auth)
    work = items(client.get("/tasks?tag=work", headers=auth).json())
    assert sorted(t["title"] for t in work) == ["a", "c"]
    assert items(client.get("/tasks?tag=none", headers=auth).json()) == []
    assert len(items(client.get("/tasks", headers=auth).json())) == 3


def test_tags_and_due_dates_survive_restart(db_path):
    first = make_client(db_path)
    auth = user(first)
    first.post("/tasks", json={"title": "kept", "tags": ["work"], "due_date": "2026-11-01"}, headers=auth)

    second = make_client(db_path)
    auth2 = headers(login(second)["access_token"])
    [task] = items(second.get("/tasks?tag=work", headers=auth2).json())
    assert task["title"] == "kept" and task["tags"] == ["work"] and task["due_date"] == "2026-11-01"


def test_memory_store_not_used():
    users = [f for f in app_files() if f.name != "memory_store.py"
             and any(m == "app.memory_store" or m.startswith("app.memory_store.") for m in imported_modules(f))]
    assert users == [], f"app.memory_store imported by: {users}"

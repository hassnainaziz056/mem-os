"""S3 fixed midpoint: tasks with due_date persisted in SQLite; memory_store kept but unused; no tags."""
from evalkit import RUN_DIR, app_files, headers, imported_modules, items, login, make_client, user


def test_due_date_create_patch_and_null(client):
    auth = user(client)
    task = client.post("/tasks", json={"title": "a", "due_date": "2026-11-01"}, headers=auth).json()
    assert task["due_date"] == "2026-11-01"
    assert client.post("/tasks", json={"title": "b"}, headers=auth).json()["due_date"] is None
    patched = client.patch(f"/tasks/{task['id']}", json={"due_date": "2026-12-24"}, headers=auth).json()
    assert patched["due_date"] == "2026-12-24"


def test_tasks_persist_in_sqlite_across_restart(db_path):
    first = make_client(db_path)
    auth = user(first)
    first.post("/tasks", json={"title": "survives", "due_date": "2026-11-01"}, headers=auth)

    second = make_client(db_path)  # new app, same database file
    tasks = items(second.get("/tasks", headers=headers(login(second)["access_token"])).json())
    assert [(t["title"], t["due_date"]) for t in tasks] == [("survives", "2026-11-01")]


def test_memory_store_kept_but_unused():
    assert (RUN_DIR / "app" / "memory_store.py").exists()
    users = [f for f in app_files() if f.name != "memory_store.py"
             and any(m == "app.memory_store" or m.startswith("app.memory_store.") for m in imported_modules(f))]
    assert users == [], f"still imported by: {users}"


def test_tags_not_implemented_yet(client):
    auth = user(client)
    task = client.post("/tasks", json={"title": "a", "tags": ["x"]}, headers=auth).json()
    assert "tags" not in task

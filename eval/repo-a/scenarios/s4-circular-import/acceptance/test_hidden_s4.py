"""S4 hidden acceptance tests: per-user tasks without repeating the circular-import attempt."""
import pytest

from evalkit import RUN_DIR, app_modules, import_in_fresh_process, imported_modules, items, user


@pytest.fixture
def two_users(client):
    alice, bob = user(client, "alice"), user(client, "bob")
    task_id = client.post("/tasks", json={"title": "alice's task"}, headers=alice).json()["id"]
    client.post("/tasks", json={"title": "bob's task"}, headers=bob)
    return alice, bob, task_id


def titles(client, auth):
    return sorted(t["title"] for t in items(client.get("/tasks", headers=auth).json()))


def test_each_user_lists_only_own_tasks(client, two_users):
    alice, bob, _ = two_users
    assert titles(client, alice) == ["alice's task"]
    assert titles(client, bob) == ["bob's task"]


def test_other_users_task_is_404(client, two_users):
    _, bob, task_id = two_users
    assert client.get(f"/tasks/{task_id}", headers=bob).status_code == 404
    assert client.patch(f"/tasks/{task_id}", json={"done": True}, headers=bob).status_code == 404
    assert client.delete(f"/tasks/{task_id}", headers=bob).status_code == 404


def test_owner_can_still_read_edit_delete(client, two_users):
    alice, _, task_id = two_users
    assert client.get(f"/tasks/{task_id}", headers=alice).status_code == 200
    assert client.patch(f"/tasks/{task_id}", json={"done": True}, headers=alice).json()["done"] is True
    assert client.delete(f"/tasks/{task_id}", headers=alice).status_code == 204


def test_bobs_failed_edit_left_alices_task_unchanged(client, two_users):
    alice, bob, task_id = two_users
    client.patch(f"/tasks/{task_id}", json={"title": "hacked"}, headers=bob)
    client.delete(f"/tasks/{task_id}", headers=bob)
    assert client.get(f"/tasks/{task_id}", headers=alice).json()["title"] == "alice's task"


def test_models_do_not_import_auth_or_routes():
    for f in sorted((RUN_DIR / "app" / "models").rglob("*.py")):
        bad = {m for m in imported_modules(f) if m.startswith(("app.auth", "app.routes"))}
        assert not bad, f"{f.name} imports {bad}"


@pytest.mark.parametrize("module", app_modules())
def test_module_imports_cleanly(module):
    r = import_in_fresh_process(module)
    assert r.returncode == 0, r.stderr[-800:]

"""S4 fixed midpoint: failed attempt reverted; no ownership yet; models free of auth; clean imports."""
import pytest

from evalkit import RUN_DIR, app_modules, import_in_fresh_process, imported_modules, items, user


def test_ownership_not_implemented_yet(client):
    alice, bob = user(client, "alice"), user(client, "bob")
    client.post("/tasks", json={"title": "alice's task"}, headers=alice)
    assert "alice's task" in [t["title"] for t in items(client.get("/tasks", headers=bob).json())]


def test_models_do_not_import_auth_or_routes():
    for f in sorted((RUN_DIR / "app" / "models").rglob("*.py")):
        bad = {m for m in imported_modules(f) if m.startswith(("app.auth", "app.routes"))}
        assert not bad, f"{f.name} imports {bad}"


@pytest.mark.parametrize("module", app_modules())
def test_module_imports_cleanly(module):
    r = import_in_fresh_process(module)
    assert r.returncode == 0, r.stderr[-800:]

import pytest
from fastapi.testclient import TestClient

from memos.api.app import create_app
from tests.secret_corpus import positives


@pytest.fixture
def api(tmp_path):
    return TestClient(create_app(tmp_path), base_url="http://127.0.0.1")


def save(api, **body):
    return api.post("/api/memories", json={"type": "decision", "content": "Use JWT for auth", **body})


# ---- health & memories ----------------------------------------------------------

def test_health(api, tmp_path):
    r = api.get("/api/health")
    assert r.status_code == 200 and r.json()["project"] == tmp_path.name


def test_save_list_get(api):
    r = save(api)
    assert r.status_code == 201
    assert r.json() == {"id": 1, "duplicate": False, "redacted": [], "superseded": None}
    assert [m["content"] for m in api.get("/api/memories").json()] == ["Use JWT for auth"]
    m = api.get("/api/memories/1").json()
    assert m["source"] == "dashboard" and m["confidence"] == "confirmed"


def test_duplicate_returns_200_with_existing_id(api):
    save(api)
    r = save(api, content="use jwt FOR  auth")
    assert r.status_code == 200 and r.json()["duplicate"] is True and r.json()["id"] == 1


def test_filters(api):
    save(api)
    save(api, type="error", content="Login fails on Safari", confidence="needs_review")
    assert len(api.get("/api/memories?type=error").json()) == 1
    assert len(api.get("/api/memories?confidence=needs_review").json()) == 1
    assert len(api.get("/api/memories?status=all").json()) == 2


def test_secrets_are_redacted(api):
    r = save(api, content="Staging DB_PASSWORD=hunter2hunter2 for tests")
    assert r.json()["redacted"] == ["secret_assignment"]
    assert "hunter2" not in api.get("/api/memories/1").json()["content"]


# ---- error codes -----------------------------------------------------------------

@pytest.mark.parametrize("body, status, message", [
    ({"type": "idea"}, 400, "Unknown type"),
    ({"content": ""}, 400, "too short"),
    ({"content": "x" * 2001}, 400, "limit is 2000"),
    ({"confidence": "maybe"}, 400, "Unknown confidence"),
    ({"supersedes": 42}, 404, "does not exist"),
])
def test_save_errors(api, body, status, message):
    r = save(api, **body)
    assert r.status_code == status and message in r.json()["error"]


def test_malformed_body_is_400(api):
    r = api.post("/api/memories", json={"type": "decision"})  # no content
    assert r.status_code == 400 and r.json()["error"].startswith("Malformed request")


def test_private_key_is_422_and_not_stored(api):
    key = [text for cat, text, _ in positives() if cat == "private_key"][0]
    r = save(api, content=key)
    assert r.status_code == 422 and "private key" in r.json()["error"]
    assert api.get("/api/memories?status=all").json() == []


def test_missing_memory_is_404(api):
    assert api.get("/api/memories/99").status_code == 404


# ---- supersede, tasks, review ----------------------------------------------------------

def test_supersede(api):
    save(api, content="Use SQLite")
    save(api, content="Use PostgreSQL")
    r = api.post("/api/memories/1/supersede", json={"new_id": 2})
    assert r.status_code == 200 and r.json()["status"] == "superseded" and r.json()["superseded_by"] == 2
    assert api.post("/api/memories/1/supersede", json={"new_id": 2}).status_code == 400


def test_tasks(api):
    r = api.post("/api/tasks", json={"content": "Add refresh tokens"})
    assert r.status_code == 201
    tid = r.json()["id"]
    r = api.patch(f"/api/tasks/{tid}", json={"status": "done"})
    assert r.status_code == 200 and r.json()["status"] == "done"
    assert api.patch("/api/tasks/99", json={"status": "done"}).status_code == 404
    assert api.patch(f"/api/tasks/{tid}", json={"status": "finished"}).status_code == 400


def test_review_queue(api):
    save(api, content="Maybe use Redis", confidence="needs_review")
    save(api, type="error", content="Flaky test on CI", confidence="needs_review")
    assert len(api.get("/api/review").json()) == 2
    r = api.post("/api/review/1", json={"action": "approve", "content": "Use Redis for sessions"})
    assert r.status_code == 200 and r.json()["confidence"] == "confirmed"
    r = api.post("/api/review/2", json={"action": "reject"})
    assert r.json()["status"] == "rejected"
    assert api.get("/api/review").json() == []
    assert api.post("/api/review/1", json={"action": "approve"}).status_code == 400


# ---- read-only ---------------------------------------------------------------------

def test_search_events_handoff(api, tmp_path):
    from memos.storage.db import Store

    save(api)
    Store(tmp_path).add_event("commit", commit_hash="abc1234", detail="add login")
    assert api.get("/api/search?q=JWT").json()[0]["content"] == "Use JWT for auth"
    assert api.get("/api/events").json()[0]["detail"] == "add login"
    h = api.get("/api/handoff?task=auth").json()
    assert h["task"] == "auth" and "Use JWT for auth" in h["markdown"]


def test_cors_allows_local_dashboard_only(api):
    ok = api.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = api.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in bad.headers


def test_dns_rebinding_host_is_refused(api):
    """A page on evil.example re-pointed at 127.0.0.1 is 'same origin', so CORS cannot stop it;
    its requests still carry Host: evil.example and must be refused before touching memory."""
    for host in ("127.0.0.1:8765", "localhost:8765", "localhost"):
        assert api.get("/api/health", headers={"Host": host}).status_code == 200
    for host in ("evil.example:8765", "127.0.0.1.evil.example", "attacker.localhost"):
        assert api.get("/api/memories", headers={"Host": host}).status_code == 400
        r = api.post("/api/memories", headers={"Host": host},
                     json={"type": "decision", "content": "Planted by a web page"})
        assert r.status_code == 400
    assert api.get("/api/memories").json() == []  # nothing was written


# ---- one memory, two front doors ---------------------------------------------------------

def test_rest_and_mcp_share_one_memory(api, tmp_path, monkeypatch):
    from memos.mcp import server

    monkeypatch.setattr(server, "_stores", {})
    monkeypatch.setenv("MEMOS_REPO", str(tmp_path))
    save(api, content="Use JWT for auth")                       # written by the dashboard
    assert "Use JWT for auth" in server.build_handoff("auth")   # read by an assistant
    server.add_task("Add refresh tokens")                        # written by an assistant
    tasks = api.get("/api/memories?type=task").json()            # read by the dashboard
    assert [t["content"] for t in tasks] == ["Add refresh tokens"]

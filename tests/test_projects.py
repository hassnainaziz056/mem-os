"""Several projects: the project list, one API for all of them, and `memos projects`."""
import sys

import pytest
from fastapi.testclient import TestClient

from memos import projects as registry
from memos.api.app import create_app
from memos.cli import main


@pytest.fixture
def two_projects(tmp_path):
    rag, ds = tmp_path / "RAG Bot", tmp_path / "churn-model"
    rag.mkdir()
    ds.mkdir()
    return registry.register(rag), registry.register(ds)


def test_register_is_idempotent_and_ids_are_unique(tmp_path):
    a = registry.register(tmp_path / "x" / "app")
    (tmp_path / "x" / "app").mkdir(parents=True)
    assert registry.register(tmp_path / "x" / "app") == a          # same folder: same entry
    b = registry.register(tmp_path / "y" / "app")                    # same name, other folder
    assert (a["id"], b["id"]) == ("app", "app-2")
    assert registry.find(str(tmp_path / "y" / "app")) == b and registry.find("app") == a
    assert registry.unregister("app") == a
    assert [p["id"] for p in registry.list_projects()] == ["app-2"]


def test_each_project_only_sees_its_own_memory(two_projects):
    rag, ds = two_projects
    api = TestClient(create_app(), base_url="http://127.0.0.1")
    assert api.post("/api/memories", params={"project": rag["id"]},
                    json={"type": "decision", "content": "Chunk documents at 500 tokens"}).status_code == 201
    assert api.post("/api/tasks", params={"project": ds["id"]},
                    json={"content": "Tune the churn model threshold"}).status_code == 201

    rag_mem = api.get("/api/memories", params={"project": rag["id"]}).json()
    ds_mem = api.get("/api/memories", params={"project": ds["id"]}).json()
    assert [m["content"] for m in rag_mem] == ["Chunk documents at 500 tokens"]
    assert [m["content"] for m in ds_mem] == ["Tune the churn model threshold"]
    assert "Chunk documents" not in api.get("/api/handoff", params={"project": ds["id"]}).json()["markdown"]
    assert api.get("/api/health", params={"project": ds["id"]}).json()["project"] == "churn-model"

    listed = {p["id"]: p for p in api.get("/api/projects").json()}
    assert listed[rag["id"]]["memories"] == 1 and listed[ds["id"]]["open_tasks"] == 1
    assert listed[rag["id"]]["default"] is False


def test_only_listed_projects_can_be_opened(two_projects, tmp_path):
    api = TestClient(create_app(), base_url="http://127.0.0.1")
    assert api.get("/api/memories").status_code == 400                      # no default, no ?project
    assert api.get("/api/memories", params={"project": "nope"}).status_code == 404
    # a folder path is not an id: the API never opens an arbitrary folder
    assert api.get("/api/memories", params={"project": str(tmp_path / "RAG Bot")}).status_code == 404


def test_started_for_one_project_it_is_the_default_and_listed(tmp_path, two_projects):
    repo = tmp_path / "web-app"
    repo.mkdir()
    api = TestClient(create_app(repo), base_url="http://127.0.0.1")
    assert api.get("/api/health").json()["id"] == "web-app"
    listed = {p["id"]: p["default"] for p in api.get("/api/projects").json()}
    assert listed == {"rag-bot": False, "churn-model": False, "web-app": True}


def test_missing_folder_is_reported_not_crashed(tmp_path):
    gone = tmp_path / "old"
    gone.mkdir()
    registry.register(gone)
    gone.rmdir()
    api = TestClient(create_app(), base_url="http://127.0.0.1")
    assert api.get("/api/projects").json()[0]["exists"] is False
    assert "no longer exists" in api.get("/api/memories", params={"project": "old"}).json()["error"]


def test_dashboard_can_remove_a_project_and_undo_it(two_projects):
    rag, ds = two_projects
    api = TestClient(create_app(), base_url="http://127.0.0.1")
    api.post("/api/memories", params={"project": rag["id"]}, json={"type": "decision", "content": "Use FAISS"})

    r = api.delete(f"/api/projects/{rag['id']}")
    assert r.status_code == 200 and r.json()["removed"]["id"] == rag["id"]
    assert [p["id"] for p in api.get("/api/projects").json()] == [ds["id"]]
    assert api.get("/api/memories", params={"project": rag["id"]}).status_code == 404
    assert api.delete(f"/api/projects/{rag['id']}").status_code == 404      # already gone

    restored = api.post(f"/api/projects/{rag['id']}/restore").json()["restored"]
    assert restored["id"] == rag["id"]
    # its memory was never deleted
    assert [m["content"] for m in api.get("/api/memories", params={"project": rag["id"]}).json()] == ["Use FAISS"]
    assert api.post(f"/api/projects/{rag['id']}/restore").status_code == 404  # only once


def test_restore_only_brings_back_what_this_api_removed(two_projects):
    api = TestClient(create_app(), base_url="http://127.0.0.1")
    assert api.post("/api/projects/never-listed/restore").status_code == 404
    assert api.delete("/api/projects/nope").status_code == 404


def test_cli_projects(tmp_path, monkeypatch, capsys):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["memos", *args])
        main()
        return capsys.readouterr().out

    assert "No projects yet" in run("projects")
    assert "Listed `demo`" in run("--repo", str(tmp_path / "demo"), "projects", "add")
    assert "demo" in run("projects", "list")
    assert "Removed `demo`" in run("projects", "remove", "demo")
    (tmp_path / "svc").mkdir()
    run("--repo", str(tmp_path / "svc"), "init", "--no-assistant-files")  # init lists the project too
    assert [p["id"] for p in registry.list_projects()] == ["svc"]

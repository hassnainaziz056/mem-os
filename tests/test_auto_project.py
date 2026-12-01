"""One MEM-OS server for several projects (Antigravity): each call finds its own project."""
import json
import sys

import pytest

from memos import integrations
from memos import projects as registry
from memos.mcp import server as s


@pytest.fixture
def auto(tmp_path, monkeypatch):
    """Server in --auto mode, run from a folder that is no project, with two listed projects."""
    monkeypatch.setattr(s, "_stores", {})
    monkeypatch.delenv("MEMOS_REPO", raising=False)
    rag, ds, elsewhere = tmp_path / "rag-app", tmp_path / "churn-model", tmp_path / "elsewhere"
    for folder in (rag, ds, elsewhere):
        folder.mkdir()
    monkeypatch.chdir(elsewhere)
    registry.register(rag)
    registry.register(ds)
    return rag, ds


def contents(project):
    return [m["content"] for m in s.store(project).list_memories(status=None)]


def test_project_setting_keeps_projects_apart(auto):
    rag, ds = auto
    assert s.save_memory("decision", "Chunk PDFs at 500 tokens", project="rag-app").startswith("Saved memory #1")
    assert s.add_task("Tune the churn threshold", project="churn-model").startswith("Added task #1")
    assert contents("rag-app") == ["Chunk PDFs at 500 tokens"]
    assert contents("churn-model") == ["Tune the churn threshold"]
    assert "Chunk PDFs" not in s.build_handoff(project="churn-model")
    assert "Chunk PDFs" in s.build_handoff(project=str(rag))        # a project folder works too


def test_home_folder_is_never_a_project(auto, monkeypatch, tmp_path):
    """~/.memos holds the project list; a folder under home must not become the 'home' project."""
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    (tmp_path / ".memos").mkdir(exist_ok=True)
    (tmp_path / ".memos" / "memos.db").write_text("")
    assert s.save_memory("decision", "x y z").startswith("Error: Which project?")


def test_without_a_project_it_asks_which_one(auto):
    reply = s.save_memory("decision", "Use pgvector for embeddings")
    assert reply.startswith("Error: Which project?") and "rag-app" in reply and "churn-model" in reply
    assert s.search_memory("pgvector", project="nope").startswith("Error: Unknown project 'nope'")


def test_current_folder_inside_a_project_is_used(auto, monkeypatch):
    rag, _ = auto
    (rag / "src" / "ingest").mkdir(parents=True)
    monkeypatch.chdir(rag / "src" / "ingest")
    s.save_memory("requirement", "Never send documents to a cloud API")
    assert contents("rag-app") == ["Never send documents to a cloud API"]


def test_a_fixed_project_refuses_another_one(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_stores", {})
    mine, other = tmp_path / "mine", tmp_path / "other"
    mine.mkdir()
    other.mkdir()
    registry.register(other)
    monkeypatch.setenv("MEMOS_REPO", str(mine))
    assert s.save_memory("decision", "Use JWT", project="other").startswith("Error: This MEM-OS connection only")
    registry.register(mine)
    assert s.save_memory("decision", "Use JWT", project="mine").startswith("Saved memory #1")


def test_open_folder_from_the_assistant_picks_the_project(tmp_path):
    """Over real MCP: the client reports its open folder (roots); no `project` setting needed."""
    import anyio
    from mcp import types
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    from memos.storage.db import Store
    project = tmp_path / "rag-app"
    project.mkdir()
    Store(project).conn.close()  # a project that uses MEM-OS (not listed)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()

    async def roots(_ctx):
        return types.ListRootsResult(roots=[types.Root(uri=project.as_uri(), name="rag-app")])

    async def run():
        params = StdioServerParameters(command=sys.executable, args=["-m", "memos.cli", "serve", "--auto"],
                                       cwd=str(elsewhere))
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w, list_roots_callback=roots) as session:
                await session.initialize()
                saved = await session.call_tool("save_memory", {"type": "decision", "content": "Use BM25 + vectors"})
                return saved.content[0].text

    assert anyio.run(run).startswith("Saved memory #1")
    assert [m["content"] for m in Store(project).list_memories()] == ["Use BM25 + vectors"]


def test_init_names_the_project_for_every_assistant(tmp_path):
    repo = tmp_path / "RAG App"
    repo.mkdir()
    integrations.install(repo)
    for path in ("CLAUDE.md", "AGENTS.md", ".agent/rules/mem-os.md", ".cursor/rules/mem-os.mdc"):
        assert 'pass `project: "rag-app"`' in (repo / path).read_text(encoding="utf-8"), path
    assert registry.find("rag-app")["path"] == str(repo.resolve())


def test_connect_antigravity_runs_agy(monkeypatch, tmp_path):
    ran = []

    def fake_run(cmd, **_):
        ran.append(cmd)
        return type("R", (), {"returncode": 1 if cmd[2] == "remove" else 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr("subprocess.run", fake_run)
    integrations.connect_antigravity(agy=tmp_path / "agy.exe")
    assert ran[0][1:] == ["mcp", "remove", "mem-os"]  # failing remove (nothing there) is fine
    assert ran[1][1:6] == ["mcp", "add", "-e", "MEMOS_SOURCE=antigravity", "mem-os"]
    assert ran[1][-3:] == ["memos.cli", "serve", "--auto"] and "--repo" not in ran[1]
    ran.clear()
    integrations.connect_antigravity(remove=True, agy=tmp_path / "agy.exe")
    assert [c[2] for c in ran] == ["remove"]

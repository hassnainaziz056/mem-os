import re

import pytest

from memos.mcp import server as s

EXPECTED_TOOLS = {
    "save_memory", "add_task", "update_task", "supersede_memory",
    "list_review", "resolve_review", "search_memory", "suggest_supersedes", "recent_events",
    "build_handoff",
}


@pytest.fixture(autouse=True)
def fresh_store(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "_stores", {})
    monkeypatch.setenv("MEMOS_REPO", str(tmp_path))


def new_id(reply: str) -> int:
    return int(re.search(r"#(\d+)", reply).group(1))


# ---- save_memory ----------------------------------------------------------

def test_save_memory_ok():
    assert s.save_memory("decision", "Use JWT for auth", "claude-code").startswith("Saved memory #1")


@pytest.mark.parametrize("kwargs, message", [
    ({"type": "idea", "content": "Use JWT"}, "Unknown type"),
    ({"type": "task", "content": "Add refresh tokens"}, "Use add_task"),
    ({"type": "decision", "content": "Use JWT", "confidence": "maybe"}, "Unknown confidence"),
    ({"type": "decision", "content": "  "}, "empty or too short"),
    ({"type": "decision", "content": "x" * 2001}, "limit is 2000"),
    ({"type": "decision", "content": "Use JWT", "source": "x" * 51}, "longer than 50"),
    ({"type": "decision", "content": "Use JWT", "supersedes": 99}, "does not exist"),
])
def test_save_memory_rejects_bad_input(kwargs, message):
    reply = s.save_memory(**kwargs)
    assert reply.startswith("Error:") and message in reply
    assert s.store().list_memories(status=None) == []


def test_save_memory_detects_duplicates():
    s.save_memory("decision", "Use JWT for auth")
    assert "Already saved as memory #1" in s.save_memory("decision", "  use jwt   FOR auth ")
    assert len(s.store().list_memories()) == 1


def test_save_memory_supersede_must_match_type():
    s.save_memory("requirement", "Must support 100 users")
    reply = s.save_memory("decision", "Use PostgreSQL", supersedes=1)
    assert "can only be superseded by another requirement" in reply


def test_save_memory_supersedes_old_decision():
    s.save_memory("decision", "Use SQLite")
    assert "Memory #1 is now superseded" in s.save_memory("decision", "Use PostgreSQL", supersedes=1)
    assert s.store().get_memory(1)["status"] == "superseded"


# ---- tasks ------------------------------------------------------------------

def test_add_and_update_task():
    tid = new_id(s.add_task("Add refresh tokens"))
    assert "Already saved as task" in s.add_task("add refresh tokens")
    assert s.update_task(tid, "done").startswith(f"Task #{tid} updated")
    assert s.store().get_memory(tid)["status"] == "done"


def test_update_task_validation():
    mid = new_id(s.save_memory("decision", "Use JWT"))
    assert "does not exist" in s.update_task(mid, "done")  # a decision is not a task
    tid = new_id(s.add_task("Add refresh tokens"))
    assert "Unknown task status" in s.update_task(tid, "finished")
    assert "too short" in s.update_task(tid, "active", content="")


# ---- supersede_memory -------------------------------------------------------

def test_supersede_memory_tool():
    old = new_id(s.save_memory("decision", "Use SQLite"))
    new = new_id(s.save_memory("decision", "Use PostgreSQL"))
    assert "cannot supersede itself" in s.supersede_memory(new, new)
    assert s.supersede_memory(old, new) == f"Memory #{old} is now superseded by #{new}."
    assert "superseded, not active" in s.supersede_memory(old, new)
    assert "Use SQLite" not in s.build_handoff()


# ---- review tools -------------------------------------------------------------

def test_review_approve_and_reject():
    assert s.list_review() == "Nothing to review."
    a = new_id(s.save_memory("decision", "Maybe use Redis for caching", "cursor", "needs_review"))
    b = new_id(s.save_memory("error", "Login fails on Safari", "cursor", "needs_review"))
    listing = s.list_review()
    assert f"[#{a}]" in listing and f"[#{b}]" in listing

    assert "approved" in s.resolve_review(a, "approve", content="Use Redis for session caching")
    row = s.store().get_memory(a)
    assert row["confidence"] == "confirmed" and row["content"] == "Use Redis for session caching"

    assert "rejected" in s.resolve_review(b, "reject")
    assert s.store().get_memory(b)["status"] == "rejected"
    assert "Login fails on Safari" not in s.build_handoff()
    assert s.list_review() == "Nothing to review."


def test_review_errors():
    mid = new_id(s.save_memory("decision", "Use JWT"))
    assert "not waiting for review" in s.resolve_review(mid, "approve")
    rid = new_id(s.save_memory("decision", "Maybe drop the ORM", confidence="needs_review"))
    assert "Unknown action" in s.resolve_review(rid, "delete")
    assert "does not exist" in s.resolve_review(999, "approve")


# ---- read tools -----------------------------------------------------------------

def test_read_tools():
    s.save_memory("decision", "Use JWT for auth")
    s.store().add_event("commit", commit_hash="abc1234", detail="add login")
    assert "Use JWT" in s.search_memory("JWT auth")
    assert "add login" in s.recent_events()
    assert "Use JWT" in s.build_handoff("auth")


# ---- over real MCP ------------------------------------------------------------------

def test_all_ten_tools_over_stdio(tmp_path):
    import sys

    import anyio
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    async def run():
        params = StdioServerParameters(command=sys.executable,
                                       args=["-m", "memos.cli", "--repo", str(tmp_path), "serve"])
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                names = {t.name for t in (await session.list_tools()).tools}
                bad = await session.call_tool("save_memory", {"type": "idea", "content": "x y z"})
                return names, bad.content[0].text

    names, bad = anyio.run(run)
    assert names == EXPECTED_TOOLS
    assert bad.startswith("Error: Unknown type")


# ---- semantic tools (found in the Day 1-8 end-to-end check) -----------------

def _fake_embed(texts):
    """Deterministic bag-of-words vectors, so tests do not need the real model."""
    import numpy as np
    single = isinstance(texts, str)
    out = []
    for t in [texts] if single else texts:
        v = np.zeros(384, dtype=np.float32)
        for w in re.findall(r"[a-z]+", t.lower()):
            v[sum(map(ord, w)) % 384] += 1
        out.append(v / (np.linalg.norm(v) or 1))
    return out[0] if single else np.stack(out)


def test_suggest_supersedes_finds_similar_decision(monkeypatch):
    from memos.retrieval import index
    monkeypatch.setattr(index, "embed_text", _fake_embed)
    monkeypatch.setattr(index, "embed_texts", _fake_embed)
    s.save_memory("decision", "Store sessions in Redis for the login flow", "claude-code")
    reply = s.suggest_supersedes("Store sessions in Postgres for the login flow", threshold=0.5)
    assert reply.startswith("[#1] Similarity:")


def test_semantic_tools_work_without_embeddings(monkeypatch):
    from memos.storage.db import Store

    def unavailable(self):
        raise ImportError("DLL load failed")
    monkeypatch.setattr(Store, "_get_semantic_index", unavailable)
    s.save_memory("error", "Tried bcrypt cost 14; login too slow", "claude-code")
    assert "#1" in s.search_memory("login slow")
    assert s.suggest_supersedes("Use bcrypt cost 12").startswith("Similarity check unavailable")


# ---- prompt: "MEM-OS: project brief" in a chat app's + menu --------------------------------

def test_project_brief_prompt_holds_instructions_and_the_brief():
    s.save_memory("error", "Importing auth inside models causes a circular import", "claude-code")
    text = s.project_brief()
    assert "where the work stands and what the next task is" in text
    assert "save_memory, add_task" in text and "circular import" in text


def test_project_brief_prompt_over_stdio(tmp_path):
    import sys

    import anyio
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    async def run():
        params = StdioServerParameters(command=sys.executable,
                                       args=["-m", "memos.cli", "--repo", str(tmp_path), "serve"])
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                prompts = (await session.list_prompts()).prompts
                got = await session.get_prompt("project_brief", {"task": "auth"})
                return prompts, got

    prompts, got = anyio.run(run)
    [p] = prompts
    assert (p.name, p.title) == ("project_brief", "MEM-OS: project brief")
    assert [a.name for a in p.arguments] == ["task", "project"] and not any(a.required for a in p.arguments)
    assert f"project `{tmp_path.name}`" in got.messages[0].content.text

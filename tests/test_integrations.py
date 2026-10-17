import json
import subprocess
import sys
from types import SimpleNamespace

import anyio
import pytest
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp import types

from memos import integrations
from memos.handoff.builder import estimate_tokens
from memos.mcp.server import resolve_source
from memos.storage.db import Store


def cli(repo, *args):
    out = subprocess.run([sys.executable, "-m", "memos.cli", "--repo", str(repo), *args],
                         capture_output=True, text=True, check=True)
    return out.stdout


# ---- memos init ---------------------------------------------------------------------

def test_init_writes_all_files(tmp_path):
    out = cli(tmp_path, "init")
    for path in ["CLAUDE.md", ".mcp.json", ".cursor/rules/mem-os.mdc", ".cursor/mcp.json"]:
        assert f"wrote     {path}" in out
        assert (tmp_path / path).exists()
    claude = json.loads((tmp_path / ".mcp.json").read_text())["mcpServers"]["mem-os"]
    cursor = json.loads((tmp_path / ".cursor/mcp.json").read_text())["mcpServers"]["mem-os"]
    assert claude["env"] == {"MEMOS_SOURCE": "claude-code"} and cursor["env"] == {"MEMOS_SOURCE": "cursor"}
    assert claude["command"] == sys.executable and claude["args"][-1] == "serve"
    assert (tmp_path / ".cursor/rules/mem-os.mdc").read_text().startswith("---\ndescription:")
    assert "alwaysApply: true" in (tmp_path / ".cursor/rules/mem-os.mdc").read_text()
    assert "build_handoff" in (tmp_path / "CLAUDE.md").read_text()
    ignored = (tmp_path / ".gitignore").read_text().splitlines()
    assert {".memos/", ".mcp.json", ".cursor/mcp.json"} <= set(ignored)


def test_init_twice_changes_nothing(tmp_path):
    cli(tmp_path, "init")
    before = {p: (tmp_path / p).read_text() for p in ["CLAUDE.md", ".mcp.json", ".gitignore"]}
    out = cli(tmp_path, "init")
    assert "wrote" not in out and out.count("unchanged") == 4
    assert before == {p: (tmp_path / p).read_text() for p in before}


def test_existing_claude_md_is_preserved(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("# My project\n\nUse tabs, not spaces.\n")
    integrations.install(tmp_path)
    text = (tmp_path / "CLAUDE.md").read_text()
    assert text.startswith("# My project\n\nUse tabs, not spaces.\n")
    # an outdated block is replaced in place, never duplicated, and the user's text stays
    (tmp_path / "CLAUDE.md").write_text(text.replace("Start of every session", "OLD RULE") + "\nMore notes.\n")
    integrations.install(tmp_path)
    text = (tmp_path / "CLAUDE.md").read_text()
    assert text.count(integrations.BEGIN) == 1 and "OLD RULE" not in text
    assert "Use tabs, not spaces." in text and text.endswith("More notes.\n")


def test_other_mcp_servers_are_kept(tmp_path):
    (tmp_path / ".mcp.json").write_text(json.dumps({"mcpServers": {"github": {"command": "gh-mcp"}}}))
    integrations.install(tmp_path)
    servers = json.loads((tmp_path / ".mcp.json").read_text())["mcpServers"]
    assert set(servers) == {"github", "mem-os"}


def test_broken_mcp_json_stops_with_a_clear_message(tmp_path):
    (tmp_path / ".mcp.json").write_text("{not json")
    with pytest.raises(SystemExit, match="not valid JSON"):
        integrations.install(tmp_path)


# ---- source labels ------------------------------------------------------------------------

def _ctx(name):
    info = SimpleNamespace(name=name)
    return SimpleNamespace(session=SimpleNamespace(client_params=SimpleNamespace(client_info=info)))


def test_resolve_source(monkeypatch):
    monkeypatch.delenv("MEMOS_SOURCE", raising=False)
    assert resolve_source("developer") == "developer"          # explicit wins
    assert resolve_source("") == "assistant"                   # nothing known
    assert resolve_source("", _ctx("cursor-vscode")) == "cursor"
    assert resolve_source("assistant", _ctx("claude-code")) == "claude-code"
    assert resolve_source("", _ctx("Zed")) == "zed"
    monkeypatch.setenv("MEMOS_SOURCE", "cursor")
    assert resolve_source("", _ctx("claude-code")) == "cursor"  # config label beats client name


@pytest.mark.parametrize("env, client_name, expected", [
    ({"MEMOS_SOURCE": "cursor"}, "some-client", "cursor"),  # label from .cursor/mcp.json
    ({}, "claude-code", "claude-code"),                     # name the client reports
])
def test_source_label_over_real_mcp(tmp_path, env, client_name, expected):
    async def run():
        params = StdioServerParameters(command=sys.executable,
                                       args=["-m", "memos.cli", "--repo", str(tmp_path), "serve"], env=env)
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w, client_info=types.Implementation(name=client_name, version="1")) as s:
                await s.initialize()
                await s.call_tool("save_memory", {"type": "decision", "content": "Use JWT for auth"})
                await s.call_tool("add_task", {"content": "Add refresh tokens"})

    anyio.run(run)
    store = Store(tmp_path)
    assert {r["source"] for r in store.list_memories()} == {expected}
    store.conn.close()


# ---- ChatGPT export ----------------------------------------------------------------------------

def test_chatgpt_export(tmp_path):
    store = Store(tmp_path)
    for i in range(80):
        store.add_memory("decision", f"auth: a long decision number {i} about the login design", "cursor")
    store.add_memory("decision", "Use JWT for auth", "claude-code")  # newest, so it survives the budget
    store.conn.close()
    out_file = tmp_path / "handoff.md"
    out = cli(tmp_path, "handoff", "--task", "auth", "--for", "chatgpt", "--max-tokens", "600", "--out", str(out_file))
    text = out_file.read_text(encoding="utf-8")
    assert text.startswith(integrations.CHATGPT_PREAMBLE)
    assert "MEM-OS updates" in text and "Use JWT for auth" in text
    assert estimate_tokens(text) <= 600 and "paste it into ChatGPT" in out
    assert "search_memory" not in text and "Ask me if you need context" in text  # ChatGPT has no tools

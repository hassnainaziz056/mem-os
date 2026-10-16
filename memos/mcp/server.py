"""MCP server exposing MEM-OS memory tools to Claude Code, Cursor, etc.

The project repository is taken from the MEMOS_REPO environment variable,
or the current working directory if it is not set.
"""
import os

from mcp.server.mcpserver import MCPServer

from memos.handoff.builder import build_handoff as _build_handoff
from memos.security.secrets import scan
from memos.storage.db import Store

mcp = MCPServer(
    "mem-os",
    instructions=(
        "MEM-OS keeps project memory shared across AI coding assistants. "
        "At the start of work call build_handoff. Save important decisions, "
        "failed attempts and unfinished tasks as you work."
    ),
)
_store: Store | None = None


def store() -> Store:
    global _store
    if _store is None:
        _store = Store(os.environ.get("MEMOS_REPO") or os.getcwd())
    return _store


def _fmt(rows) -> str:
    if not rows:
        return "No results."
    return "\n".join(f"[#{r['id']}] ({r['type']}, {r['status']}) {r['content']}" for r in rows)


BLOCKED_MSG = "Not saved: the text contains a private key. Remove it and save again without the key."


def _note(found: list[str]) -> str:
    return f" Secrets redacted: {', '.join(found)}." if found else ""


@mcp.tool()
def save_memory(type: str, content: str, source: str = "assistant",
                confidence: str = "confirmed", supersedes: int | None = None) -> str:
    """Save a project memory.

    type: decision | requirement | error | state_note (use add_task for tasks)
    confidence: confirmed | likely | needs_review
    supersedes: id of an older memory this one replaces (it is kept as history)
    """
    res = scan(content)
    if res.blocked:
        return BLOCKED_MSG
    mem_id = store().add_memory(type, res.clean, source, confidence, supersedes)
    return f"Saved memory #{mem_id}.{_note(res.found)}"


@mcp.tool()
def add_task(content: str, source: str = "assistant") -> str:
    """Add a pending task for this project."""
    res = scan(content)
    if res.blocked:
        return BLOCKED_MSG
    return f"Added task #{store().add_memory('task', res.clean, source)}.{_note(res.found)}"


@mcp.tool()
def update_task(id: int, status: str = "done", content: str | None = None) -> str:
    """Update a task: status is active or done; content optionally rewrites it."""
    res = scan(content) if content else None
    if res and res.blocked:
        return BLOCKED_MSG
    store().update_memory(id, res.clean if res else None, status)
    return f"Task #{id} updated.{_note(res.found) if res else ''}"


@mcp.tool()
def search_memory(query: str, limit: int = 10) -> str:
    """Search active project memories related to a query."""
    return _fmt(store().search(query, limit))


@mcp.tool()
def recent_events(limit: int = 20) -> str:
    """List the most recent Git/file development events."""
    rows = store().recent_events(limit)
    if not rows:
        return "No events recorded yet."
    return "\n".join(f"{e['created_at']} {e['kind']} {e['path'] or e['detail'] or ''}" for e in rows)


@mcp.tool()
def build_handoff(task: str | None = None) -> str:
    """Build a compact handoff brief so another assistant can continue the work."""
    return _build_handoff(store(), task)


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()

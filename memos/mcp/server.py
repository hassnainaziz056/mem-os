"""MCP server exposing MEM-OS memory tools to Claude Code, Cursor, etc.

The project repository is taken from the MEMOS_REPO environment variable,
or the current working directory if it is not set.
"""
import os

from mcp.server.mcpserver import MCPServer

from memos.handoff.builder import build_handoff as _build_handoff
from memos.security.secrets import redact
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


@mcp.tool()
def save_memory(type: str, content: str, source: str = "assistant",
                confidence: str | None = None, supersedes: int | None = None) -> str:
    """Save a project memory.

    type: decision | requirement | error | state_note (use add_task for tasks)
    confidence: confirmed | likely | needs_review
    supersedes: id of an older memory this one replaces (it is kept as history)
    """
    clean, found = redact(content)
    mem_id = store().add_memory(type, clean, source, confidence, supersedes)
    note = f" Secrets redacted: {', '.join(found)}." if found else ""
    return f"Saved memory #{mem_id}.{note}"


@mcp.tool()
def add_task(content: str, source: str = "assistant") -> str:
    """Add a pending task for this project."""
    clean, _ = redact(content)
    return f"Added task #{store().add_memory('task', clean, source)}."


@mcp.tool()
def update_task(id: int, status: str = "done", content: str | None = None) -> str:
    """Update a task: status is active or done; content optionally rewrites it."""
    store().update_memory(id, redact(content)[0] if content else None, status)
    return f"Task #{id} updated."


@mcp.tool()
def search_memory(query: str, limit: int = 10) -> str:
    """Search active project memories related to a query."""
    return _fmt(store().search(query, limit))

@mcp.tool()
def suggest_supersedes(
    content: str,
    threshold: float = 0.85,
    limit: int = 5,
) -> str:
    """Find existing decisions that a new decision may replace."""

    clean, _ = redact(content)

    suggestions = store().suggest_supersedes(
        clean,
        threshold,
        limit,
    )

    if not suggestions:
        return "No similar active decisions found."

    return "\n".join(
        f"[#{memory['id']}] "
        f"Similarity: {score:.3f} | "
        f"{memory['content']}"
        for memory, score in suggestions
    )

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

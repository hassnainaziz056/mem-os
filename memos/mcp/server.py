"""MCP server exposing MEM-OS memory tools to Claude Code, Cursor, etc.

The project repository is taken from the MEMOS_REPO environment variable,
or the current working directory if it is not set.
"""
import functools
import os

from mcp.server.mcpserver import MCPServer

from memos.handoff.builder import build_handoff as _build_handoff
from memos.security import validation as v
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


def _friendly(fn):
    """Turn validation failures into a message the calling assistant can act on."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except v.ValidationError as e:
            return f"Error: {e}"
    return wrapper


# ---- write tools --------------------------------------------------------

@mcp.tool()
@_friendly
def save_memory(type: str, content: str, source: str = "assistant",
                confidence: str = "confirmed", supersedes: int | None = None) -> str:
    """Save a project memory.

    type: decision | requirement | error | state_note (use add_task for tasks)
    confidence: confirmed | likely | needs_review
    supersedes: id of an older memory this one replaces (it is kept as history)
    """
    v.check_type(type)
    v.check_confidence(confidence)
    source = v.check_source(source)
    res = scan(v.check_content(content))
    if res.blocked:
        return BLOCKED_MSG
    dup = v.find_duplicate(store(), type, res.clean)
    if dup:
        return f"Already saved as memory #{dup['id']}; nothing new was stored."
    if supersedes is not None:
        v.check_supersede(store(), supersedes, type)
    mem_id = store().add_memory(type, res.clean, source, confidence, supersedes)
    replaced = f" Memory #{supersedes} is now superseded." if supersedes is not None else ""
    return f"Saved memory #{mem_id}.{replaced}{_note(res.found)}"


@mcp.tool()
@_friendly
def add_task(content: str, source: str = "assistant") -> str:
    """Add a pending task for this project."""
    source = v.check_source(source)
    res = scan(v.check_content(content))
    if res.blocked:
        return BLOCKED_MSG
    dup = v.find_duplicate(store(), "task", res.clean)
    if dup:
        return f"Already saved as task #{dup['id']}; nothing new was stored."
    return f"Added task #{store().add_memory('task', res.clean, source)}.{_note(res.found)}"


@mcp.tool()
@_friendly
def update_task(id: int, status: str = "done", content: str | None = None) -> str:
    """Update a task: status is active or done; content optionally rewrites it."""
    v.check_task_update(store(), id, status)
    res = scan(v.check_content(content)) if content is not None else None
    if res and res.blocked:
        return BLOCKED_MSG
    store().update_memory(id, res.clean if res else None, status)
    return f"Task #{id} updated.{_note(res.found) if res else ''}"


@mcp.tool()
@_friendly
def supersede_memory(old_id: int, new_id: int) -> str:
    """Mark an older memory as replaced by a newer one of the same type. The old one is kept as history."""
    new = v.get_active(store(), new_id)
    v.check_supersede(store(), old_id, new["type"], new_id)
    store().supersede(old_id, new_id)
    return f"Memory #{old_id} is now superseded by #{new_id}."


# ---- review tools -------------------------------------------------------

@mcp.tool()
@_friendly
def list_review() -> str:
    """List active memories marked needs_review, waiting for the developer to approve or reject."""
    rows = store().list_memories(confidence="needs_review")
    if not rows:
        return "Nothing to review."
    return "\n".join(f"[#{r['id']}] ({r['type']}, from {r['source']}) {r['content']}" for r in rows)


@mcp.tool()
@_friendly
def resolve_review(id: int, action: str, content: str | None = None) -> str:
    """Resolve a needs_review memory.

    action: approve (becomes confirmed; content optionally corrects the text) | reject (kept as history, never shown in handoffs)
    """
    row = v.get_active(store(), id)
    if row["confidence"] != "needs_review":
        raise v.ValidationError(f"Memory #{id} is {row['confidence']}, not waiting for review.")
    if action == "approve":
        res = scan(v.check_content(content)) if content is not None else None
        if res and res.blocked:
            return BLOCKED_MSG
        if res:
            store().update_memory(id, content=res.clean)
        store().set_confidence(id, "confirmed")
        return f"Memory #{id} approved.{_note(res.found) if res else ''}"
    if action == "reject":
        store().update_memory(id, status="rejected")
        return f"Memory #{id} rejected; it is kept as history but no longer used."
    raise v.ValidationError(f"Unknown action '{action}'. Use 'approve' or 'reject'.")


# ---- read tools ---------------------------------------------------------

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

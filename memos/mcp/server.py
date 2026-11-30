"""MCP server exposing MEM-OS memory tools to Claude Code, Cursor, etc.

The project repository is taken from the MEMOS_REPO environment variable,
or the current working directory if it is not set. All rules live in
memos/service.py; this file only turns results into text for assistants.
"""
import functools
import os

from mcp.server.mcpserver import Context, MCPServer

from memos import service
from memos.handoff.builder import DEFAULT_MAX_TOKENS
from memos.handoff.builder import build_handoff as _build_handoff
from memos.security import validation as v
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


BLOCKED_MSG = "Not saved: the text contains a private key. Remove it and save again without the key."


def _note(found: list[str]) -> str:
    return f" Secrets redacted: {', '.join(found)}." if found else ""


def resolve_source(given: str | None, ctx: Context | None = None) -> str:
    """Who is saving: an explicit source, else the config label (MEMOS_SOURCE), else the MCP client's name."""
    if given and given.strip() and given.strip().lower() != "assistant":
        return given.strip()
    if os.environ.get("MEMOS_SOURCE"):
        return os.environ["MEMOS_SOURCE"]
    try:
        name = ctx.session.client_params.client_info.name.lower()
    except AttributeError:  # no context (direct call) or the client sent no name
        return "assistant"
    if "cursor" in name:
        return "cursor"
    if "claude" in name and "code" in name:
        return "claude-code"
    return name[:50] or "assistant"


def _friendly(fn):
    """Turn rule failures into a message the calling assistant can act on."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except v.BlockedError:
            return BLOCKED_MSG
        except v.ValidationError as e:
            return f"Error: {e}"
    return wrapper


# ---- write tools --------------------------------------------------------

@mcp.tool()
@_friendly
def save_memory(type: str, content: str, source: str = "", confidence: str | None = None,
                supersedes: int | None = None, ctx: Context | None = None) -> str:
    """Save a project memory.

    type: decision | requirement | error | state_note (use add_task for tasks)
    confidence: confirmed | likely | needs_review
    supersedes: id of an older memory this one replaces (it is kept as history)
    source: leave empty; MEM-OS records which assistant saved it
    """
    r = service.save_memory(store(), type, content, resolve_source(source, ctx), confidence, supersedes)
    if r.duplicate:
        return f"Already saved as memory #{r.id}; nothing new was stored."
    replaced = f" Memory #{r.superseded} is now superseded." if r.superseded is not None else ""
    return f"Saved memory #{r.id}.{replaced}{_note(r.redacted)}"


@mcp.tool()
@_friendly
def add_task(content: str, source: str = "", ctx: Context | None = None) -> str:
    """Add a pending task for this project. source: leave empty; MEM-OS records which assistant saved it."""
    r = service.add_task(store(), content, resolve_source(source, ctx))
    if r.duplicate:
        return f"Already saved as task #{r.id}; nothing new was stored."
    return f"Added task #{r.id}.{_note(r.redacted)}"


@mcp.tool()
@_friendly
def update_task(id: int, status: str = "done", content: str | None = None) -> str:
    """Update a task: status is active or done; content optionally rewrites it."""
    return f"Task #{id} updated.{_note(service.update_task(store(), id, status, content))}"


@mcp.tool()
@_friendly
def supersede_memory(old_id: int, new_id: int) -> str:
    """Mark an older memory as replaced by a newer one of the same type. The old one is kept as history."""
    service.supersede(store(), old_id, new_id)
    return f"Memory #{old_id} is now superseded by #{new_id}."


# ---- review tools -------------------------------------------------------

@mcp.tool()
@_friendly
def list_review() -> str:
    """List active memories marked needs_review, waiting for the developer to approve or reject."""
    rows = service.list_review(store())
    if not rows:
        return "Nothing to review."
    return "\n".join(f"[#{r['id']}] ({r['type']}, from {r['source']}) {r['content']}" for r in rows)


@mcp.tool()
@_friendly
def resolve_review(id: int, action: str, content: str | None = None) -> str:
    """Resolve a needs_review memory.

    action: approve (becomes confirmed; content optionally corrects the text) | reject (kept as history, never shown in handoffs)
    """
    found = service.resolve_review(store(), id, action, content)
    if action == "reject":
        return f"Memory #{id} rejected; it is kept as history but no longer used."
    return f"Memory #{id} approved.{_note(found)}"


# ---- read tools ---------------------------------------------------------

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

    try:
        suggestions = store().suggest_supersedes(
            clean,
            threshold,
            limit,
        )
    except (ImportError, OSError):  # embeddings unavailable (e.g. a DLL blocked by Windows)
        return ("Similarity check unavailable: the embedding model could not be loaded. "
                "Use search_memory to find the older decision instead.")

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
def build_handoff(task: str | None = None, max_tokens: int = DEFAULT_MAX_TOKENS) -> str:
    """Build a compact handoff brief so another assistant can continue the work.
    Call this first, before answering, in any conversation about this project.

    task: what you are about to work on; memories related to it are put first.
    max_tokens: size budget for the brief (default 1500).
    """
    return _build_handoff(store(), task, max(200, max_tokens))


# ---- prompts (chat apps show these in their "+" / attach menu) ----------------------
BRIEF_PROMPT = """We are continuing work on the project `{name}`. Below is its MEM-OS brief: the decisions
made so far, approaches that already failed, pending tasks and recent changes.

Read it, then tell me in a few lines where the work stands and what the next task is.
Follow its decisions and do not repeat its failed attempts. While we work, save new decisions,
failed attempts and unfinished tasks with the MEM-OS tools (save_memory, add_task), so the next
session can continue from here.

"""


@mcp.prompt(name="project_brief", title="MEM-OS: project brief",
            description="Start this chat with the project's memory: decisions, failed attempts and what to do next.")
def project_brief(task: str = "") -> str:
    """task (optional): what you want to work on; related memories are put first."""
    s = store()
    return BRIEF_PROMPT.format(name=s.repo.name) + _build_handoff(s, task.strip() or None, DEFAULT_MAX_TOKENS)


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()

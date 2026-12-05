"""MCP server exposing MEM-OS memory tools to Claude Code, Cursor, Antigravity, etc.

Which project's memory a call uses:
1. MEMOS_REPO set (`memos --repo X serve`, written per project by `memos init`): always that
   project. A `project` argument naming another project is refused.
2. Otherwise (`memos serve --auto`, one server for every project, as Antigravity needs):
   the tool's `project` argument (id from `memos projects`, or a folder that uses MEM-OS),
   else the folder the assistant has open (MCP roots), else the current folder.
All rules live in memos/service.py; this file only turns results into text for assistants.
"""
import functools
import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from mcp.server.mcpserver import Context, MCPServer

from memos import projects as registry
from memos import service
from memos.handoff.builder import build_handoff as _build_handoff
from memos.security import validation as v
from memos.security.secrets import redact
from memos.storage.db import Store

mcp = MCPServer(
    "mem-os",
    instructions=(
        "MEM-OS keeps project memory shared across AI coding assistants. "
        "At the start of work call build_handoff. Save important decisions, "
        "failed attempts and unfinished tasks as you work. "
        "If the project's rules (AGENTS.md, CLAUDE.md) give a MEM-OS project name, pass it as "
        "`project` in every MEM-OS call; otherwise leave `project` empty."
    ),
)
_stores: dict[str, Store] = {}


def _open(path: Path) -> Store:
    key = os.path.normcase(str(path.resolve()))
    if key not in _stores:
        _stores[key] = Store(path)
    return _stores[key]


def _same(a: Path, b: Path) -> bool:
    return os.path.normcase(str(a.resolve())) == os.path.normcase(str(b.resolve()))


def _known() -> str:
    names = ", ".join(f"{e['id']} ({e['path']})" for e in registry.list_projects())
    return f"Known projects: {names}." if names else "No projects yet: run `memos init` in the project folder."


def _uses_memos(folder: Path) -> bool:
    """A folder with a MEM-OS database. The home folder never counts: ~/.memos holds the project list."""
    if _same(folder, Path.home()) or _same(folder / ".memos", registry.registry_path().parent):
        return False
    return (folder / ".memos" / "memos.db").is_file()


def _lookup(project: str) -> Path:
    """A project id from `memos projects`, or the folder of a project that uses MEM-OS."""
    entry = registry.find(project)
    if entry:
        return Path(entry["path"])
    folder = Path(project).expanduser()
    if folder.is_absolute() and _uses_memos(folder):
        return folder
    raise v.ValidationError(f"Unknown project '{project}'. {_known()}")


def _project_containing(path: Path) -> Path | None:
    """The project a folder belongs to: a listed project that contains it, else the nearest
    parent folder with a MEM-OS database."""
    path = path.resolve()
    listed = [Path(e["path"]) for e in registry.list_projects()]
    inside = [p for p in listed if path == p.resolve() or p.resolve() in path.parents]
    if inside:
        return max(inside, key=lambda p: len(str(p)))
    for folder in (path, *path.parents):
        if _uses_memos(folder):
            return folder
    return None


def _open_folders(ctx: Context | None) -> list[Path]:
    """Folders the assistant has open (MCP roots), if it supports that; else []."""
    if ctx is None:
        return []
    try:
        import anyio.from_thread
        roots = anyio.from_thread.run(ctx.session.list_roots).roots
    except Exception:  # noqa: BLE001 - client without roots, no back-channel, or not in a worker thread
        return []
    folders = []
    for root in roots:
        uri = urlparse(str(root.uri))
        if uri.scheme == "file":
            path = unquote(uri.path)
            if os.name == "nt" and path.startswith("/") and path[2:3] == ":":
                path = path[1:]  # /C:/x -> C:/x
            folders.append(Path((uri.netloc and f"//{uri.netloc}") + path))
    return folders


def store(project: str | None = None, ctx: Context | None = None) -> Store:
    """The Store this call works on (see the module docstring for the order)."""
    fixed = os.environ.get("MEMOS_REPO")
    if project and project.strip():
        chosen = _lookup(project.strip())
        if fixed and not _same(chosen, Path(fixed)):
            raise v.ValidationError(f"This MEM-OS connection only serves the project in {fixed}; "
                                    "leave `project` empty.")
        return _open(chosen)
    if fixed:
        return _open(Path(fixed))
    for folder in [*_open_folders(ctx), Path.cwd()]:
        found = _project_containing(folder)
        if found:
            return _open(found)
    raise v.ValidationError("Which project? Pass `project` with its MEM-OS name (see the project's "
                            f"AGENTS.md or CLAUDE.md). {_known()}")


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
                supersedes: int | None = None, project: str = "", ctx: Context | None = None) -> str:
    """Save a project memory.

    type: decision | requirement | error | state_note (use add_task for tasks)
    confidence: confirmed | likely | needs_review
    supersedes: id of an older memory this one replaces (it is kept as history)
    source: leave empty; MEM-OS records which assistant saved it
    """
    r = service.save_memory(store(project, ctx), type, content, resolve_source(source, ctx), confidence, supersedes)
    if r.duplicate:
        return f"Already saved as memory #{r.id}; nothing new was stored."
    replaced = f" Memory #{r.superseded} is now superseded." if r.superseded is not None else ""
    return f"Saved memory #{r.id}.{replaced}{_note(r.redacted)}"


@mcp.tool()
@_friendly
def add_task(content: str, source: str = "", project: str = "", ctx: Context | None = None) -> str:
    """Add a pending task for this project. source: leave empty; MEM-OS records which assistant saved it."""
    r = service.add_task(store(project, ctx), content, resolve_source(source, ctx))
    if r.duplicate:
        return f"Already saved as task #{r.id}; nothing new was stored."
    return f"Added task #{r.id}.{_note(r.redacted)}"


@mcp.tool()
@_friendly
def update_task(id: int, status: str = "done", content: str | None = None, project: str = "",
                ctx: Context | None = None) -> str:
    """Update a task: status is active or done; content optionally rewrites it."""
    return f"Task #{id} updated.{_note(service.update_task(store(project, ctx), id, status, content))}"


@mcp.tool()
@_friendly
def supersede_memory(old_id: int, new_id: int, project: str = "", ctx: Context | None = None) -> str:
    """Mark an older memory as replaced by a newer one of the same type. The old one is kept as history."""
    service.supersede(store(project, ctx), old_id, new_id)
    return f"Memory #{old_id} is now superseded by #{new_id}."


# ---- review tools -------------------------------------------------------

@mcp.tool()
@_friendly
def list_review(project: str = "", ctx: Context | None = None) -> str:
    """List active memories marked needs_review, waiting for the developer to approve or reject."""
    rows = service.list_review(store(project, ctx))
    if not rows:
        return "Nothing to review."
    return "\n".join(f"[#{r['id']}] ({r['type']}, from {r['source']}) {r['content']}" for r in rows)


@mcp.tool()
@_friendly
def resolve_review(id: int, action: str, content: str | None = None, project: str = "",
                   ctx: Context | None = None) -> str:
    """Resolve a needs_review memory.

    action: approve (becomes confirmed; content optionally corrects the text) | reject (kept as history, never shown in handoffs)
    """
    found = service.resolve_review(store(project, ctx), id, action, content)
    if action == "reject":
        return f"Memory #{id} rejected; it is kept as history but no longer used."
    return f"Memory #{id} approved.{_note(found)}"


# ---- read tools ---------------------------------------------------------

@mcp.tool()
@_friendly
def search_memory(query: str, limit: int = 10, project: str = "", ctx: Context | None = None) -> str:
    """Search active project memories related to a query."""
    return _fmt(store(project, ctx).search(query, limit))

@mcp.tool()
@_friendly
def suggest_supersedes(
    content: str,
    threshold: float = 0.85,
    limit: int = 5,
    project: str = "",
    ctx: Context | None = None,
) -> str:
    """Find existing decisions that a new decision may replace."""

    clean, _ = redact(content)

    try:
        suggestions = store(project, ctx).suggest_supersedes(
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
@_friendly
def recent_events(limit: int = 20, project: str = "", ctx: Context | None = None) -> str:
    """List the most recent Git/file development events."""
    rows = store(project, ctx).recent_events(limit)
    if not rows:
        return "No events recorded yet."
    return "\n".join(f"{e['created_at']} {e['kind']} {e['path'] or e['detail'] or ''}" for e in rows)


@mcp.tool()
@_friendly
def build_handoff(task: str | None = None, max_tokens: int | None = None, project: str = "",
                  ctx: Context | None = None) -> str:
    """Build a compact handoff brief so another assistant can continue the work.
    Call this first, before answering, in any conversation about this project.

    task: what you are about to work on; memories related to it are put first.
    max_tokens: size budget for the brief. Leave it empty: the brief then grows by itself from
        1500 tokens in steps of 1500 (up to 6000) until every current memory fits.
    """
    return _build_handoff(store(project, ctx), task, None if max_tokens is None else max(200, max_tokens))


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
def project_brief(task: str = "", project: str = "", ctx: Context | None = None) -> str:
    """task (optional): what you want to work on; related memories are put first."""
    s = store(project, ctx)
    return BRIEF_PROMPT.format(name=s.repo.name) + _build_handoff(s, task.strip() or None)


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()

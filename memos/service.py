"""Shared rules for every way into MEM-OS (MCP tools, REST API, CLI).

Order for every write: validation -> secret filter -> duplicate check -> storage.
Functions return data and raise memos.security.validation errors; each front
door (MCP text, REST JSON) decides how to present them.
"""
from dataclasses import dataclass, field

from memos.security import validation as v
from memos.security.secrets import ScanResult, scan
from memos.storage.db import Store

BLOCKED_REASON = "The text contains a private key. Remove it and save again without the key."


@dataclass
class SaveResult:
    id: int
    duplicate: bool = False
    redacted: list[str] = field(default_factory=list)
    superseded: int | None = None


def _clean(content: str | None) -> ScanResult:
    res = scan(v.check_content(content))
    if res.blocked:
        raise v.BlockedError(BLOCKED_REASON)
    return res


def save_memory(store: Store, type: str, content: str, source: str = "assistant",
                confidence: str | None = "confirmed", supersedes: int | None = None) -> SaveResult:
    """confidence=None lets the store choose it from the source (developer -> confirmed, else likely)."""
    v.check_type(type)
    if confidence is not None:
        v.check_confidence(confidence)
    source = v.check_source(source)
    res = _clean(content)
    dup = v.find_duplicate(store, type, res.clean)
    if dup:
        return SaveResult(dup["id"], duplicate=True)
    if supersedes is not None:
        v.check_supersede(store, supersedes, type)
    mem_id = store.add_memory(type, res.clean, source, confidence, supersedes)
    return SaveResult(mem_id, redacted=res.found, superseded=supersedes)


def add_task(store: Store, content: str, source: str = "assistant") -> SaveResult:
    source = v.check_source(source)
    res = _clean(content)
    dup = v.find_duplicate(store, "task", res.clean)
    if dup:
        return SaveResult(dup["id"], duplicate=True)
    return SaveResult(store.add_memory("task", res.clean, source), redacted=res.found)


def update_task(store: Store, id: int, status: str = "done", content: str | None = None) -> list[str]:
    """Return the names of any secrets redacted from the new content."""
    v.check_task_update(store, id, status)
    res = _clean(content) if content is not None else None
    store.update_memory(id, res.clean if res else None, status)
    return res.found if res else []


def supersede(store: Store, old_id: int, new_id: int) -> None:
    new = v.get_active(store, new_id)
    v.check_supersede(store, old_id, new["type"], new_id)
    store.supersede(old_id, new_id)


def list_review(store: Store):
    return store.list_memories(confidence="needs_review")


def resolve_review(store: Store, id: int, action: str, content: str | None = None) -> list[str]:
    """Approve or reject a needs_review memory. Return the names of any secrets redacted."""
    row = v.get_active(store, id)
    if row["confidence"] != "needs_review":
        raise v.ValidationError(f"Memory #{id} is {row['confidence']}, not waiting for review.")
    if action == "approve":
        res = _clean(content) if content is not None else None
        if res:
            store.update_memory(id, content=res.clean)
        store.set_confidence(id, "confirmed")
        return res.found if res else []
    if action == "reject":
        store.update_memory(id, status="rejected")
        return []
    raise v.ValidationError(f"Unknown action '{action}'. Use 'approve' or 'reject'.")


def get_memory(store: Store, id: int):
    row = store.get_memory(id)
    if row is None:
        raise v.NotFoundError(f"Memory #{id} does not exist.")
    return row

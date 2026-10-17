"""Checks run on every memory before it is stored (after the secret filter).

Each check raises ValidationError with a message written for the assistant that
called the tool, so it can fix the call and try again.
"""
import re

from memos.storage.db import CONFIDENCE, MEMORY_TYPES, Store

MIN_CONTENT = 3
MAX_CONTENT = 2000  # a memory is a short note, not a pasted file
MAX_SOURCE = 50
TASK_STATUSES = {"active", "done"}


class ValidationError(ValueError):
    pass


class NotFoundError(ValidationError):
    """The memory or task the call refers to does not exist."""


class BlockedError(ValidationError):
    """The content contains something that must never be stored (a private key)."""


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def check_content(content: str | None) -> str:
    text = (content or "").strip()
    if len(text) < MIN_CONTENT:
        raise ValidationError("Content is empty or too short. Describe the memory in at least a few words.")
    if len(text) > MAX_CONTENT:
        raise ValidationError(
            f"Content is {len(text)} characters; the limit is {MAX_CONTENT}. "
            "Save a short summary instead of pasting code or logs."
        )
    return text


def check_type(type: str, allow_task: bool = False) -> None:
    if type == "task" and not allow_task:
        raise ValidationError("Use add_task to save tasks.")
    if type not in MEMORY_TYPES:
        allowed = sorted(MEMORY_TYPES - ({"task"} if not allow_task else set()))
        raise ValidationError(f"Unknown type '{type}'. Use one of: {', '.join(allowed)}.")


def check_confidence(confidence: str) -> None:
    if confidence not in CONFIDENCE:
        raise ValidationError(f"Unknown confidence '{confidence}'. Use one of: {', '.join(sorted(CONFIDENCE))}.")


def check_source(source: str | None) -> str:
    text = (source or "").strip()
    if not text:
        raise ValidationError("Source is empty. Use your tool name, e.g. 'claude-code' or 'cursor'.")
    if len(text) > MAX_SOURCE:
        raise ValidationError(f"Source is longer than {MAX_SOURCE} characters.")
    return text


def find_duplicate(store: Store, type: str, content: str):
    """Return an active memory of the same type with the same text (ignoring case and spacing)."""
    target = normalise(content)
    for row in store.list_memories(type=type):
        if normalise(row["content"]) == target:
            return row
    return None


def get_active(store: Store, id: int, what: str = "Memory"):
    row = store.get_memory(id)
    if row is None:
        raise NotFoundError(f"{what} #{id} does not exist.")
    if row["status"] != "active":
        raise ValidationError(f"{what} #{id} is {row['status']}, not active.")
    return row


def check_supersede(store: Store, old_id: int, new_type: str, new_id: int | None = None):
    if new_id is not None and old_id == new_id:
        raise ValidationError("A memory cannot supersede itself.")
    old = get_active(store, old_id)
    if old["type"] != new_type:
        raise ValidationError(f"Memory #{old_id} is a {old['type']}; it can only be superseded by another {old['type']}.")
    return old


def check_task_update(store: Store, id: int, status: str):
    row = store.get_memory(id)
    if row is None or row["type"] != "task":
        raise NotFoundError(f"Task #{id} does not exist.")
    if status not in TASK_STATUSES:
        raise ValidationError(f"Unknown task status '{status}'. Use 'active' or 'done'.")
    return row

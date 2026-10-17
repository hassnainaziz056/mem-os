"""Build the Markdown handoff brief for the next coding assistant.

Pipeline: select candidates -> rank by relevance -> fit a token budget by
priority -> render Markdown with size stats.

Priority when space runs out (most useful for continuing the work first):
    1 pending tasks, 2 known errors / failed attempts, 3 decisions,
    4 latest project-state notes, 5 requirements, 6 recent development events,
    7 unconfirmed (needs_review) memories.
When a task is given, decisions, requirements and errors unrelated to it,
and older state notes, drop to the end of the queue. Superseded and rejected
memories are never included.
"""
import math
from collections import defaultdict
from dataclasses import dataclass

from memos.retrieval import rank
from memos.storage.db import Store

DEFAULT_MAX_TOKENS = 1500
CHARS_PER_TOKEN = 4  # common rule of thumb for English text; no tokenizer dependency
LATEST_STATE_NOTES = 3
MAX_COMMITS = 5
MAX_FILES = 8
EVENT_WINDOW = 200
FOOTER_RESERVE = 160  # room for the size/coverage line at the end

# section key -> (heading, priority); render order is the order of this dict
SECTIONS = {
    "state_note": ("Current project state", 4),
    "task": ("Pending tasks", 1),
    "error": ("Known errors / failed attempts (do not repeat)", 2),
    "decision": ("Decisions", 3),
    "requirement": ("Requirements", 5),
    "events": ("Recent development events", 6),
    "review": ("Unconfirmed (needs review, treat as hints)", 7),
}
UNRELATED = 8  # priority for memories unrelated to the task
DEMOTE_WHEN_UNRELATED = {"error", "decision", "requirement"}


@dataclass
class HandoffResult:
    markdown: str
    chars: int
    est_tokens: int
    max_tokens: int
    included: int  # memories in the brief
    candidates: int  # active memories that could have been included
    task: str | None = None


@dataclass
class _Item:
    section: str
    priority: int
    score: float
    order: int  # newer first; breaks ties deterministically
    line: str
    is_memory: bool = True


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def _memory_line(r, unconfirmed: bool = False) -> str:
    flag = ""
    if unconfirmed:
        flag = " _(unconfirmed)_"
    elif r["confidence"] == "likely":
        flag = " _(likely)_"
    return f"- [#{r['id']}] {r['content']}{flag} ({r['source']}, {r['created_at'][:10]})"


def _memory_items(store: Store, task: str | None) -> list[_Item]:
    rows = store.list_memories()  # active only: superseded, rejected and done are excluded
    scores = rank(task or "", rows) if task else [0.0] * len(rows)
    newest_states = {r["id"] for r in rows if r["type"] == "state_note"}
    newest_states = set(sorted(newest_states, reverse=True)[:LATEST_STATE_NOTES])

    items = []
    for r, score in zip(rows, scores):
        if r["confidence"] == "needs_review":
            section = "review"
        else:
            section = r["type"]
        priority = SECTIONS[section][1]
        if section == "state_note" and r["id"] not in newest_states:
            priority = UNRELATED
        if task and section in DEMOTE_WHEN_UNRELATED and score == 0:
            priority = UNRELATED
        items.append(_Item(section, priority, score, r["id"],
                           _memory_line(r, unconfirmed=section == "review")))
    return items


def _event_items(store: Store) -> list[_Item]:
    events = store.recent_events(EVENT_WINDOW)  # newest first
    items, rank_ = [], 0

    def add(line: str) -> None:
        nonlocal rank_
        rank_ += 1
        # earlier lines (branch, newest commits) win ties against later ones
        items.append(_Item("events", SECTIONS["events"][1], 0.0, -rank_, line, is_memory=False))

    branch = next((e["branch"] for e in events if e["branch"]), None)
    if branch:
        add(f"- Current branch: `{branch}`")
    for e in [e for e in events if e["kind"] == "commit"][:MAX_COMMITS]:
        ref = (e["commit_hash"] or "")[:7]
        add(f"- Commit `{ref}`: {e['detail'] or ''} ({e['created_at'][:16].replace('T', ' ')})")
    files: dict[str, list] = defaultdict(list)
    for e in events:
        if e["kind"] == "file_change" and e["path"]:
            files[e["path"]].append(e["created_at"])
    busiest = sorted(files.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:MAX_FILES]
    for path, times in busiest:
        last = max(times)[:16].replace("T", " ")
        count = f"{len(times)} times" if len(times) > 1 else "once"
        add(f"- `{path}` changed {count} (last {last})")
    return items


def build_handoff_report(store: Store, task: str | None = None, max_tokens: int = DEFAULT_MAX_TOKENS,
                         more_hint: str = "Call search_memory for the rest.") -> HandoffResult:
    """more_hint: what to tell the reader when memories were left out (tool users can search)."""
    task = (task or "").strip() or None
    header = f"# MEM-OS handoff: {store.repo.name}\n"
    if task:
        header += f"\n**Continuing task:** {task}\n"
    budget = max_tokens * CHARS_PER_TOKEN - len(header) - FOOTER_RESERVE

    items = _memory_items(store, task) + _event_items(store)
    candidates = sum(i.is_memory for i in items)
    queue = sorted(items, key=lambda i: (i.priority, -i.score, -i.order))

    chosen: dict[str, list[_Item]] = defaultdict(list)
    used = 0
    for item in queue:
        cost = len(item.line) + 1
        if not chosen[item.section]:
            cost += len(SECTIONS[item.section][0]) + 5  # "\n## " + heading + "\n"
        if used + cost > budget:
            continue  # a shorter item further down may still fit
        chosen[item.section].append(item)
        used += cost

    parts = [header]
    for key, (heading, _) in SECTIONS.items():
        if chosen[key]:
            body = sorted(chosen[key], key=lambda i: (-i.score, -i.order))
            if key == "events":
                body = sorted(chosen[key], key=lambda i: -i.order)
            parts.append(f"\n## {heading}\n" + "\n".join(i.line for i in body) + "\n")
    included = sum(i.is_memory for items_ in chosen.values() for i in items_)
    if not included and not chosen["events"]:
        parts.append("\nNo project memory yet. Save decisions, tasks and failed attempts as you work.\n")

    body = "".join(parts)
    more = f" {more_hint}" if included < candidates else ""
    footer = f"\n_{included} of {candidates} memories shown, ~{estimate_tokens(body)} tokens.{more}_\n"
    markdown = body + footer
    return HandoffResult(markdown, len(markdown), estimate_tokens(markdown), max_tokens,
                         included, candidates, task)


def build_handoff(store: Store, task: str | None = None, max_tokens: int = DEFAULT_MAX_TOKENS) -> str:
    return build_handoff_report(store, task, max_tokens).markdown

"""Build the Markdown handoff brief for the next coding assistant."""
from memos.storage.db import Store

SECTIONS = [
    ("state_note", "Current project state"),
    ("decision", "Decisions"),
    ("requirement", "Requirements"),
    ("error", "Known errors / failed attempts (do not repeat)"),
    ("task", "Pending tasks"),
]


def build_handoff(store: Store, task: str | None = None, max_events: int = 10) -> str:
    relevant = {r["id"] for r in store.search(task)} if task else None
    lines = [f"# MEM-OS handoff: {store.repo.name}"]
    if task:
        lines.append(f"\n**Continuing task:** {task}")

    for mem_type, title in SECTIONS:
        rows = store.list_memories(type=mem_type)
        # state notes and pending tasks are always included; others are filtered by relevance
        if relevant is not None and mem_type not in ("state_note", "task"):
            rows = [r for r in rows if r["id"] in relevant] or rows
        if not rows:
            continue
        lines.append(f"\n## {title}")
        for r in rows:
            flag = "" if r["confidence"] == "confirmed" else f" _({r['confidence']})_"
            lines.append(f"- [#{r['id']}] {r['content']}{flag}  — {r['source']}, {r['created_at'][:10]}")

    events = store.recent_events(max_events)
    if events:
        lines.append("\n## Recent development events")
        for e in events:
            what = e["path"] or e["detail"] or ""
            ref = f" ({e['commit_hash'][:7]})" if e["commit_hash"] else ""
            lines.append(f"- {e['created_at']} {e['kind']}: {what}{ref}")

    return "\n".join(lines) + "\n"

"""Compare the Day 1 (v1), keyword-ranked (v2) and embeddings-ranked (v3) Handoff Builder on the seeded fake project.

Run: python tests/handoff_benchmark.py
Numbers go in the report: brief size, memories shown, how on-topic the
decisions are, and stale (superseded/rejected/done) memories leaked.
"""
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memos import retrieval  # noqa: E402
from memos.handoff import builder  # noqa: E402
from memos.handoff.builder import build_handoff_report, estimate_tokens  # noqa: E402
from memos.storage.db import Store  # noqa: E402
from tests import fake_project  # noqa: E402

TASKS = [("auth", "fix the auth login flow"), ("payments", "payments refund handling"),
         ("database", "database migration script"),
         # reworded: the task shares few or no words with the memories it needs
         ("auth", "users cannot sign in after their session expires"),
         ("payments", "customers want their money back"),
         ("database", "change the table schema and add an index"), (None, None)]


def keyword_search(store: Store, query: str, limit: int = 10):
    """Store.search as it was on Day 1 (before embeddings)."""
    words = [w for w in query.lower().split() if len(w) > 2]
    scored = [(sum(w in r["content"].lower() for w in words), r) for r in store.list_memories()]
    return [r for s, r in sorted(scored, key=lambda x: -x[0]) if s > 0][:limit]


def v2_handoff(store: Store, task: str | None) -> str:
    """The current builder with keyword ranking (as on Day 6)."""
    builder.rank = retrieval.keyword_rank
    try:
        return build_handoff_report(store, task).markdown
    finally:
        builder.rank = retrieval.rank


def v1_handoff(store: Store, task: str | None = None) -> str:
    """The Day 1 builder, copied unchanged in behaviour for comparison."""
    sections = [("state_note", "Current project state"), ("decision", "Decisions"),
                ("requirement", "Requirements"), ("error", "Known errors / failed attempts (do not repeat)"),
                ("task", "Pending tasks")]
    relevant = {r["id"] for r in keyword_search(store, task)} if task else None
    lines = [f"# MEM-OS handoff: {store.repo.name}"]
    if task:
        lines.append(f"\n**Continuing task:** {task}")
    for mem_type, title in sections:
        rows = store.list_memories(type=mem_type)
        if relevant is not None and mem_type not in ("state_note", "task"):
            rows = [r for r in rows if r["id"] in relevant] or rows
        if rows:
            lines.append(f"\n## {title}")
            lines += [f"- [#{r['id']}] {r['content']}  — {r['source']}, {r['created_at'][:10]}" for r in rows]
    events = store.recent_events(10)
    if events:
        lines.append("\n## Recent development events")
        lines += [f"- {e['created_at']} {e['kind']}: {e['path'] or e['detail'] or ''}" for e in events]
    return "\n".join(lines) + "\n"


def decisions_on_topic(markdown: str, area: str | None) -> str:
    m = re.search(r"## Decisions\n(.*?)(?=\n## |\n_|\Z)", markdown, re.S)
    lines = [ln for ln in (m.group(1).strip().splitlines() if m else []) if ln.startswith("- [#")]
    if not area or not lines:
        return "-"
    on = sum(ln.split("] ", 1)[1].startswith(f"{area}:") for ln in lines)
    return f"{on}/{len(lines)} ({on / len(lines):.0%})"


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        hidden = fake_project.build(tmp)
        store = Store(tmp)
        stale = {i for ids in hidden.values() for i in ids}
        candidates = len(store.list_memories())
        print(f"Fake project: {candidates} active memories, {len(stale)} superseded/rejected/done, "
              f"{len(store.recent_events(1000))} events\n")
        print(f"{'task':<50} {'ver':<4} {'chars':>7} {'~tokens':>8} {'memories':>9} {'on-topic decisions':>20} {'stale':>6}")
        for area, task in TASKS:
            for ver, md in (("v1", v1_handoff(store, task)), ("v2", v2_handoff(store, task)),
                            ("v3", build_handoff_report(store, task).markdown)):
                shown = {int(x) for x in re.findall(r"\[#(\d+)\]", md)}
                print(f"{task or '(no task)':<50} {ver:<4} {len(md):>7} {estimate_tokens(md):>8} "
                      f"{len(shown):>9} {decisions_on_topic(md, area):>20} {len(shown & stale):>6}")
        store.conn.close()


if __name__ == "__main__":
    main()

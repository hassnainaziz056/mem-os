"""A seeded fake project with ~200 memories and 150 events, for handoff tests and the benchmark.

Five areas (auth, payments, ui, database, deploy) so relevance can be checked:
every memory's content names its area, e.g. "auth: ...".
"""
import random

from memos.storage.db import Store

SEED = 7
AREAS = {
    "auth": ["JWT login flow", "refresh token rotation", "password reset email", "session timeout",
             "OAuth callback", "auth middleware"],
    "payments": ["Stripe webhook", "refund handling", "invoice PDF", "currency rounding",
                 "subscription renewal", "checkout page"],
    "ui": ["navbar layout", "dark mode toggle", "form validation messages", "mobile breakpoints",
           "loading spinners", "toast notifications"],
    "database": ["users table index", "migration script", "connection pool size", "soft deletes",
                 "query N+1 problem", "backup schedule"],
    "deploy": ["Docker image size", "CI pipeline cache", "staging env vars", "health check endpoint",
               "log rotation", "rollback script"],
}
VERBS = {
    "decision": ["Chose", "Decided on", "Standardised", "Switched to a new approach for"],
    "requirement": ["Must support", "Required:", "Client needs", "Spec requires"],
    "error": ["Failed attempt at", "Bug found in", "Do not retry the old fix for", "Crash caused by"],
    "task": ["Finish", "Write tests for", "Refactor", "Investigate"],
    "state_note": ["Work in progress on", "Paused work on", "Half done:", "Next up after"],
}
COUNTS = {"decision": 60, "requirement": 30, "error": 30, "task": 50, "state_note": 20}
FILES = {"auth": "app/auth.py", "payments": "app/payments.py", "ui": "web/src/App.tsx",
         "database": "app/models.py", "deploy": "Dockerfile"}


def build(repo) -> dict:
    """Fill a store and return the ids of memories that must never appear in a handoff."""
    rnd = random.Random(SEED)
    store = Store(repo)
    hidden = {"superseded": [], "rejected": [], "done": []}
    n = 0
    for type, count in COUNTS.items():
        for _ in range(count):
            n += 1
            area = rnd.choice(sorted(AREAS))
            topic = rnd.choice(AREAS[area])
            text = f"{area}: {rnd.choice(VERBS[type])} {topic} (note {n}), see the {area} module for details"
            confidence = "needs_review" if rnd.random() < 0.08 else rnd.choice(["confirmed"] * 4 + ["likely"])
            mem_id = store.add_memory(type, text, rnd.choice(["claude-code", "cursor"]), confidence)
            roll = rnd.random()
            if type == "decision" and roll < 0.2:
                newer = store.add_memory(type, f"{area}: Replaced the earlier choice on {topic} (note {n}b)",
                                         "claude-code", "confirmed", supersedes=mem_id)
                assert newer
                hidden["superseded"].append(mem_id)
            elif type == "task" and roll < 0.3:
                store.update_memory(mem_id, status="done")
                hidden["done"].append(mem_id)
            elif confidence == "needs_review" and roll < 0.5:
                store.update_memory(mem_id, status="rejected")
                hidden["rejected"].append(mem_id)

    for i in range(150):
        area = rnd.choice(sorted(AREAS))
        if i % 10 == 0:
            store.add_event("commit", branch="feature/handoff-v2", commit_hash=f"{rnd.getrandbits(40):010x}",
                            detail=f"{area}: work on {rnd.choice(AREAS[area])}")
        else:
            store.add_event("file_change", path=FILES[area], branch="feature/handoff-v2")
    store.conn.close()  # Windows cannot delete a temp folder while the database is open
    return hidden

import re

import pytest

from memos.handoff.builder import build_handoff, build_handoff_report
from memos.storage.db import Store
from tests import fake_project


@pytest.fixture(scope="module")
def big(tmp_path_factory):
    """Built once per module: the handoff is read-only, so tests can share it."""
    repo = tmp_path_factory.mktemp("fake_project")
    hidden = fake_project.build(repo)
    return Store(repo), hidden


def section(markdown: str, heading: str) -> str:
    m = re.search(rf"## {re.escape(heading)}\n(.*?)(?=\n## |\n_|\Z)", markdown, re.S)
    return m.group(1) if m else ""


def ids_in(text: str) -> set[int]:
    return {int(x) for x in re.findall(r"\[#(\d+)\]", text)}


# ---- size budget ------------------------------------------------------------------

@pytest.mark.parametrize("budget", [300, 800, 1500, 3000])
def test_brief_stays_within_budget(big, budget):
    store, _ = big
    r = build_handoff_report(store, "fix the auth login flow", budget)
    assert r.est_tokens <= budget
    assert r.chars == len(r.markdown)
    assert r.included == len(ids_in(r.markdown))
    assert r.included < r.candidates and "Call search_memory for the rest" in r.markdown


def test_everything_fits_with_a_huge_budget(big):
    store, _ = big
    r = build_handoff_report(store, max_tokens=100_000)
    assert r.included == r.candidates
    assert "search_memory" not in r.markdown


# ---- never stale ------------------------------------------------------------------------

@pytest.mark.parametrize("task", [None, "auth", "payments refund", "database migration"])
def test_superseded_rejected_and_done_never_appear(big, task):
    store, hidden = big
    shown = ids_in(build_handoff(store, task, max_tokens=100_000))
    for kind, ids in hidden.items():
        assert not shown & set(ids), f"{kind} memories leaked into the handoff"


# ---- relevance and priority ------------------------------------------------------------

def test_related_decisions_win_when_space_is_tight(big):
    store, _ = big
    md = build_handoff(store, "authentication login refresh token", max_tokens=1500)
    decisions = section(md, "Decisions")
    assert decisions, "expected some decisions in the brief"
    assert all(line.split("] ", 1)[1].startswith("auth:") for line in decisions.strip().splitlines())


def test_tasks_and_errors_are_kept_before_decisions(tmp_path):
    s = Store(tmp_path)
    for i in range(3):
        s.add_memory("task", f"auth: pending task number {i}", "cursor")
        s.add_memory("error", f"auth: failed attempt number {i}", "cursor")
    for i in range(40):
        s.add_memory("decision", f"auth: a fairly long decision about the auth design, number {i}", "cursor")
    md = build_handoff(s, "auth", max_tokens=400)
    assert len(ids_in(section(md, "Pending tasks"))) == 3
    assert len(ids_in(section(md, "Known errors / failed attempts (do not repeat)"))) == 3
    assert 0 < len(ids_in(section(md, "Decisions"))) < 40


def test_unconfirmed_memories_are_separate_and_marked(tmp_path):
    s = Store(tmp_path)
    s.add_memory("decision", "Use JWT for auth", "cursor")
    s.add_memory("decision", "Maybe move auth to Keycloak", "cursor", "needs_review")
    md = build_handoff(s, "auth")
    assert "Keycloak" not in section(md, "Decisions")
    assert "Keycloak" in section(md, "Unconfirmed (needs review, treat as hints)")
    assert "_(unconfirmed)_" in md


def test_only_latest_state_notes_get_priority(tmp_path):
    s = Store(tmp_path)
    for i in range(6):
        s.add_memory("state_note", f"state number {i} of the project", "cursor")
    for i in range(30):  # lower priority than the 3 newest state notes, higher than the older ones
        s.add_memory("requirement", f"requirement number {i} that must be met", "cursor")
    md = build_handoff(s, max_tokens=420)
    assert ids_in(section(md, "Requirements")), "budget should leave room for some requirements"
    states = section(md, "Current project state")
    assert "state number 5" in states and "state number 0" not in states


# ---- events summary --------------------------------------------------------------------------

def test_events_are_grouped(tmp_path):
    s = Store(tmp_path)
    for _ in range(7):
        s.add_event("file_change", path="app/auth.py", branch="feature/auth")
    s.add_event("file_change", path="README.md")
    for i in range(8):
        s.add_event("commit", commit_hash=f"{i:07d}abc", detail=f"commit message {i}")
    events = section(build_handoff(s), "Recent development events")
    assert "Current branch: `feature/auth`" in events
    assert "`app/auth.py` changed 7 times" in events
    assert "`README.md` changed once" in events
    assert events.count("Commit `") == 5 and "commit message 7" in events and "commit message 0" not in events


# ---- determinism, empty project, front doors ---------------------------------------------------

def test_same_input_same_brief(big):
    store, _ = big
    assert build_handoff(store, "payments refund", 900) == build_handoff(store, "payments refund", 900)


def test_empty_project(tmp_path):
    md = build_handoff(Store(tmp_path), "anything")
    assert "No project memory yet" in md and "0 of 0 memories" in md


def test_rest_returns_stats_and_mcp_takes_budget(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from memos.api.app import create_app
    from memos.mcp import server

    fake_project.build(tmp_path)
    body = TestClient(create_app(tmp_path), base_url="http://127.0.0.1").get("/api/handoff", params={"task": "auth", "max_tokens": 600}).json()
    assert body["est_tokens"] <= 600 and body["max_tokens"] == 600 and body["included"] < body["candidates"]

    monkeypatch.setattr(server, "_stores", {})
    monkeypatch.setenv("MEMOS_REPO", str(tmp_path))
    small, large = server.build_handoff("auth", 300), server.build_handoff("auth", 3000)
    assert len(small) < len(large)


# ---- automatic size: 1500, then +1500 per step, never above 6000 ------------------------------

def _tasks(s: Store, n: int) -> None:
    for i in range(n):  # ~150 characters per line in the brief, about 37 tokens
        s.add_memory("task", f"task {i:03d}: wire the reporting module to the new storage layer and keep the old "
                             f"export working until every caller has moved over", "cursor")


def test_auto_size_stays_at_1500_for_a_small_project(tmp_path):
    s = Store(tmp_path)
    _tasks(s, 5)
    r = build_handoff_report(s)
    assert (r.auto, r.step, r.max_tokens, r.ceiling) == (True, 1, 1500, 6000)
    assert r.included == r.candidates == 5


def test_auto_size_grows_one_step_when_memories_do_not_fit(tmp_path):
    s = Store(tmp_path)
    _tasks(s, 50)  # about 7,500 characters: too much for 1500 tokens, enough room in 3000
    assert build_handoff_report(s, max_tokens=1500).included < 50
    r = build_handoff_report(s)
    assert (r.step, r.max_tokens) == (2, 3000)
    assert r.included == r.candidates == 50 and r.est_tokens <= 3000
    assert "search_memory" not in r.markdown


def test_auto_size_never_goes_above_6000(tmp_path):
    s = Store(tmp_path)
    _tasks(s, 400)  # far more than 6000 tokens of memories
    r = build_handoff_report(s)
    assert (r.step, r.max_tokens, r.ceiling) == (4, 6000, 6000)
    assert r.est_tokens <= 6000
    assert r.included < r.candidates and "Call search_memory for the rest" in r.markdown


def test_an_explicit_size_is_used_exactly(tmp_path):
    s = Store(tmp_path)
    _tasks(s, 50)
    r = build_handoff_report(s, max_tokens=1500)
    assert (r.auto, r.max_tokens, r.ceiling) == (False, 1500, 1500)
    assert r.est_tokens <= 1500 and r.included < r.candidates


def test_front_doors_use_the_automatic_size(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from memos import integrations
    from memos.api.app import create_app
    from memos.handoff.builder import estimate_tokens
    from memos.mcp import server

    s = Store(tmp_path)
    _tasks(s, 50)
    body = TestClient(create_app(tmp_path), base_url="http://127.0.0.1").get("/api/handoff").json()
    assert body["auto"] and body["max_tokens"] == 3000 and body["included"] == 50

    monkeypatch.setattr(server, "_stores", {})
    monkeypatch.setenv("MEMOS_REPO", str(tmp_path))
    assert len(ids_in(server.build_handoff())) == 50

    text = integrations.chatgpt_export(s, None)  # instructions + brief share the size
    assert estimate_tokens(text) <= 3000 and len(ids_in(text)) == 50

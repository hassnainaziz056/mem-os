
from unittest.mock import patch

from memos.handoff.builder import build_handoff
from memos.security.secrets import redact
from memos.storage.db import Store


def test_supersede_keeps_history(tmp_path):
    s = Store(tmp_path)
    old = s.add_memory("decision", "Use SQLite for the database", "claude-code")
    new = s.add_memory(
        "decision",
        "Use PostgreSQL instead of SQLite",
        "claude-code",
        supersedes=old,
    )

    assert [r["id"] for r in s.list_memories("decision")] == [new]
    assert s.get_memory(old)["status"] == "superseded"
    assert s.get_memory(old)["superseded_by"] == new


def test_redact_common_secrets():
    text, found = redact(
        "OPENAI_API_KEY=sk-proj-abcdefghijklmnopqrstuvwx and AKIAABCDEFGHIJKLMNOP"
    )

    assert "sk-proj" not in text and "AKIA" not in text
    assert "openai_key" in found and "aws_access_key" in found


def test_handoff_excludes_superseded_and_includes_tasks(tmp_path):
    s = Store(tmp_path)

    old = s.add_memory("decision", "Sessions stored in cookies", "claude-code")
    new = s.add_memory(
        "decision",
        "Use JWT for authentication",
        "claude-code",
        supersedes=old,
    )
    s.add_memory(
        "error",
        "Circular import between auth and users; fixed by moving models",
        "claude-code",
    )
    s.add_memory("task", "Implement refresh tokens", "claude-code")
    s.add_event("commit", commit_hash="abc1234def", detail="add login endpoint")

    # This test checks handoff formatting, not embedding-model performance.
    with patch.object(s, "search", return_value=[s.get_memory(new)]):
        brief = build_handoff(s, task="finish JWT authentication")

    assert "Use JWT" in brief and "cookies" not in brief
    assert "refresh tokens" in brief and "abc1234" in brief


def test_store_is_safe_to_share_between_threads(tmp_path, monkeypatch):
    """The REST API serves the dashboard's parallel requests from worker threads that share one Store."""
    import threading

    monkeypatch.setenv("MEMOS_AUTO_VAULT", "0")
    s = Store(tmp_path)
    for i in range(30):
        s.add_memory("decision", f"Decision number {i} about the theme", "claude-code")
        s.add_event("file_change", f"src/file{i}.ts")
    errors = []

    def reader():
        try:
            for _ in range(150):
                assert len(s.recent_events(500)) == 30
                assert len(s.list_memories("decision")) >= 30
        except Exception as e:  # pragma: no cover - only on failure
            errors.append(repr(e))

    def writer():
        try:
            for i in range(40):
                s.add_event("file_change", f"src/new{i}.ts")
        except Exception as e:  # pragma: no cover - only on failure
            errors.append(repr(e))

    threads = [threading.Thread(target=reader) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    w = threading.Thread(target=writer)
    r = [threading.Thread(target=lambda: [s.list_memories("decision") for _ in range(100)]) for _ in range(4)]
    for t in [w, *r]:
        t.start()
    for t in [w, *r]:
        t.join()
    assert errors == [] and len(s.recent_events(500)) == 70

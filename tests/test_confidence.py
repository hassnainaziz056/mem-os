
from memos.storage.db import Store


def test_developer_memory_is_confirmed(tmp_path):
    store = Store(tmp_path)
    memory_id = store.add_memory(
        "decision", "Use SQLite", "developer"
    )
    assert store.get_memory(memory_id)["confidence"] == "confirmed"
    store.conn.close()


def test_assistant_memory_is_likely(tmp_path):
    store = Store(tmp_path)
    memory_id = store.add_memory(
        "decision", "Use PostgreSQL", "assistant"
    )
    assert store.get_memory(memory_id)["confidence"] == "likely"
    store.conn.close()


def test_explicit_needs_review_is_preserved(tmp_path):
    store = Store(tmp_path)
    memory_id = store.add_memory(
        "decision",
        "Unverified database choice",
        "assistant",
        confidence="needs_review",
    )
    assert store.get_memory(memory_id)["confidence"] == "needs_review"
    store.conn.close()

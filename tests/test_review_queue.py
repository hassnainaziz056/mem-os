
import pytest

from memos.storage.db import Store


def test_list_pending_reviews(tmp_path):
    store = Store(tmp_path)

    pending_id = store.add_memory(
        "decision",
        "Confirm database choice",
        "developer",
        confidence="needs_review",
    )
    store.add_memory(
        "decision",
        "Database choice is confirmed",
        "developer",
        confidence="confirmed",
    )

    pending = store.list_pending_reviews()

    assert [memory["id"] for memory in pending] == [pending_id]
    store.conn.close()


def test_approve_memory(tmp_path):
    store = Store(tmp_path)

    memory_id = store.add_memory(
        "decision",
        "Use SQLite",
        "developer",
        confidence="needs_review",
    )

    store.approve_memory(memory_id)

    memory = store.get_memory(memory_id)
    assert memory["confidence"] == "confirmed"
    assert memory["status"] == "active"
    store.conn.close()


def test_reject_memory(tmp_path):
    store = Store(tmp_path)

    memory_id = store.add_memory(
        "decision",
        "Unverified database choice",
        "developer",
        confidence="needs_review",
    )

    store.reject_memory(memory_id)

    memory = store.get_memory(memory_id)
    assert memory["status"] == "superseded"
    assert memory["confidence"] == "needs_review"
    assert memory_id not in [
        item["id"] for item in store.list_pending_reviews()
    ]
    store.conn.close()


def test_review_actions_reject_unknown_ids(tmp_path):
    store = Store(tmp_path)

    with pytest.raises(KeyError):
        store.approve_memory(999)

    with pytest.raises(KeyError):
        store.reject_memory(999)

    store.conn.close()




import numpy as np
from memos.retrieval import index as retrieval_index


def test_rejected_memory_disappears_from_semantic_search(
    tmp_path, monkeypatch
):
    class FakeModel:
        def encode(self, texts, **kwargs):
            if isinstance(texts, str):
                texts = [texts]

            vectors = np.zeros((len(texts), 384), dtype=np.float32)

            for i, text in enumerate(texts):
                vectors[i, 0] = 1.0

            return vectors

    fake_model = FakeModel()

    monkeypatch.setattr(
        retrieval_index, "embed_texts", fake_model.encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", fake_model.encode
    )

    store = Store(tmp_path)

    memory_id = store.add_memory(
        "decision",
        "Unverified database choice",
        "developer",
        confidence="needs_review",
    )

    # Initialize semantic search before rejection.
    store.search("database choice")

    store.reject_memory(memory_id)

    results = store.search("database choice")
    result_ids = [memory["id"] for memory in results]

    assert memory_id not in result_ids
    store.conn.close()

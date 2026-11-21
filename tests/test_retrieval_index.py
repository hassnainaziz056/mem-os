
from datetime import datetime, timedelta, timezone
import numpy as np
import pytest

from memos.retrieval import index as retrieval_index
from memos.storage.db import Store


class FakeModel:
    def encode(self, texts, **kwargs):
        if isinstance(texts, str):
            texts = [texts]

        vectors = np.zeros((len(texts), 384), dtype=np.float32)

        for i, text in enumerate(texts):
            if "database" in text.lower() or "sqlite" in text.lower():
                vectors[i, 0] = 1.0
            else:
                vectors[i, 1] = 1.0

        return vectors


@pytest.fixture
def store(tmp_path):
    db = Store(tmp_path)
    yield db
    db.conn.close()


def test_search_returns_matching_memory(store, monkeypatch):
    monkeypatch.setattr(
        retrieval_index, "embed_texts", FakeModel().encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", FakeModel().encode
    )

    store.add_memory("decision", "Use SQLite for the database", "developer")
    store.add_memory("task", "Create the user interface", "developer")

    retriever = retrieval_index.SemanticIndex(store)
    results = retriever.search("SQLite database")

    assert len(results) >= 1
    assert results[0]["content"] == "Use SQLite for the database"


def test_search_excludes_superseded_memories(store, monkeypatch):
    monkeypatch.setattr(
        retrieval_index, "embed_texts", FakeModel().encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", FakeModel().encode
    )

    old_id = store.add_memory(
        "decision", "Use SQLite for the database", "developer"
    )
    new_id = store.add_memory(
        "decision", "Use SQLite for the database", "developer"
    )
    store.supersede(old_id, new_id)

    retriever = retrieval_index.SemanticIndex(store)
    results = retriever.search("SQLite database")

    result_ids = [memory["id"] for memory in results]

    assert old_id not in result_ids
    assert new_id in result_ids


def test_search_rejects_empty_query(store):
    retriever = retrieval_index.SemanticIndex(store)

    with pytest.raises(ValueError):
        retriever.search("   ")


def test_store_search_includes_memories_added_after_index_creation(
    store, monkeypatch
):
    monkeypatch.setattr(
        retrieval_index, "embed_texts", FakeModel().encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", FakeModel().encode
    )

    # First search initializes the store's semantic index.
    store.add_memory("task", "Create the user interface", "developer")
    assert store.search("user interface")[0]["content"] == (
        "Create the user interface"
    )

    # A memory added afterward should also become searchable.
    new_id = store.add_memory(
        "decision", "Use SQLite for the database", "developer"
    )
    results = store.search("SQLite database")

    assert new_id in [memory["id"] for memory in results]


def test_store_search_excludes_superseded_memory(
    store, monkeypatch
):
    monkeypatch.setattr(
        retrieval_index, "embed_texts", FakeModel().encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", FakeModel().encode
    )

    old_id = store.add_memory(
        "decision", "Use SQLite for the database", "developer"
    )
    store.search("SQLite database")  # Initialize the index.

    new_id = store.add_memory(
        "decision",
        "Use PostgreSQL for the database",
        "developer",
        supersedes=old_id,
    )

    results = store.search("SQLite database")
    result_ids = [memory["id"] for memory in results]

    assert new_id in result_ids
    assert old_id not in result_ids


def test_store_search_reflects_updated_memory_content(
    store, monkeypatch
):
    monkeypatch.setattr(
        retrieval_index, "embed_texts", FakeModel().encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", FakeModel().encode
    )

    memory_id = store.add_memory(
        "decision", "Use SQLite for the database", "developer"
    )

    # Initialize the index with the original content.
    store.search("SQLite database")

    store.update_memory(
        memory_id,
        content="Create the user interface",
    )

    results = store.search("user interface")
    result_ids = [memory["id"] for memory in results]

    assert memory_id in result_ids
    assert store.get_memory(memory_id)["content"] == (
        "Create the user interface"
    )


def test_suggest_supersedes_returns_similar_decisions(
    store, monkeypatch
):
    monkeypatch.setattr(
        retrieval_index, "embed_texts", FakeModel().encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", FakeModel().encode
    )

    old_id = store.add_memory(
        "decision", "Use SQLite for the database", "developer"
    )

    suggestions = store.suggest_supersedes(
        "Use SQLite for the database",
        threshold=0.85,
    )

    suggested_ids = [
        memory["id"] for memory, score in suggestions
    ]

    assert old_id in suggested_ids


def test_suggest_supersedes_excludes_tasks_and_unrelated_decisions(
    store, monkeypatch
):
    monkeypatch.setattr(
        retrieval_index, "embed_texts", FakeModel().encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", FakeModel().encode
    )

    task_id = store.add_memory(
        "task", "Use SQLite for the database", "assistant"
    )

    unrelated_id = store.add_memory(
        "decision", "Create the user interface", "developer"
    )

    suggestions = store.suggest_supersedes(
        "Use SQLite for the database",
        threshold=0.85,
    )

    suggested_ids = [
        memory["id"] for memory, score in suggestions
    ]

    assert task_id not in suggested_ids
    assert unrelated_id not in suggested_ids

def test_search_ranks_newer_memories_higher(store, monkeypatch):
    monkeypatch.setattr(
        retrieval_index, "embed_texts", FakeModel().encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", FakeModel().encode
    )

    old_id = store.add_memory(
        "decision", "Use SQLite for the database", "developer"
    )

    new_id = store.add_memory(
        "decision", "Use SQLite for the database", "developer"
    )

    old_timestamp = (
        datetime.now(timezone.utc) - timedelta(days=90)
    ).isoformat(timespec="seconds")

    store.conn.execute(
        "UPDATE memories SET created_at = ? WHERE id = ?",
        (old_timestamp, old_id),
    )
    store.conn.commit()

    results = store.search(
        "Use SQLite for the database",
        limit=2,
    )

    assert results[0]["id"] == new_id
    assert results[1]["id"] == old_id


def test_store_search_returns_empty_for_empty_database(
    store, monkeypatch
):
    monkeypatch.setattr(
        retrieval_index, "embed_texts", FakeModel().encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", FakeModel().encode
    )

    results = store.search("Find project memories")

    assert results == []


def test_store_search_with_single_memory(store, monkeypatch):
    monkeypatch.setattr(
        retrieval_index, "embed_texts", FakeModel().encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", FakeModel().encode
    )

    memory_id = store.add_memory(
        "decision",
        "Use SQLite for the project database",
        "developer",
    )

    results = store.search("SQLite database", limit=5)

    assert len(results) == 1
    assert results[0]["id"] == memory_id


def test_store_search_with_1000_memories(store, monkeypatch):
    monkeypatch.setattr(
        retrieval_index, "embed_texts", FakeModel().encode
    )
    monkeypatch.setattr(
        retrieval_index, "embed_text", FakeModel().encode
    )

    for number in range(1000):
        store.add_memory(
            "decision",
            f"Project memory number {number}",
            "developer",
        )

    target_id = store.add_memory(
        "decision",
        "Use SQLite for the project database",
        "developer",
    )

    results = store.search("SQLite database", limit=5)

    assert len(results) == 5
    assert target_id in [memory["id"] for memory in results]

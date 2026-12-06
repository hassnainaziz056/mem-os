
import numpy as np
import pytest

from memos.retrieval import embeddings


class FakeModel:
    def encode(self, texts, **kwargs):
        if isinstance(texts, str):
            return np.ones(384, dtype=np.float32) / np.sqrt(384)

        return np.ones((len(texts), 384), dtype=np.float32)


def test_embed_text_returns_float32_vector(monkeypatch):
    monkeypatch.setattr(embeddings, "get_model", lambda: FakeModel())

    vector = embeddings.embed_text("Store project memories")

    assert vector.shape == (384,)
    assert vector.dtype == np.float32


def test_embed_text_rejects_empty_text():
    with pytest.raises(ValueError):
        embeddings.embed_text("")


def test_embed_texts_returns_multiple_vectors(monkeypatch):
    monkeypatch.setattr(embeddings, "get_model", lambda: FakeModel())

    vectors = embeddings.embed_texts(["Decision one", "Decision two"])

    assert vectors.shape == (2, 384)
    assert vectors.dtype == np.float32


def test_embed_texts_returns_empty_array():
    vectors = embeddings.embed_texts([])

    assert vectors.shape == (0, 0)
    assert vectors.dtype == np.float32


def _fake_sentence_transformers(monkeypatch, cached: bool) -> list[dict]:
    """Replace the library with a stub that records how the model was requested."""
    import sys
    import types

    calls: list[dict] = []

    class Loader(FakeModel):
        def __init__(self, name, **kwargs):
            calls.append(kwargs)
            if kwargs.get("local_files_only") and not cached:
                raise OSError("not in the local cache")

    monkeypatch.setitem(sys.modules, "sentence_transformers", types.SimpleNamespace(SentenceTransformer=Loader))
    monkeypatch.setattr(embeddings, "_model", None)
    return calls


def test_cached_model_loads_without_network(monkeypatch):
    calls = _fake_sentence_transformers(monkeypatch, cached=True)

    embeddings.get_model()

    assert calls == [{"local_files_only": True}]  # one load, from the cache only


def test_missing_model_is_downloaded_once(monkeypatch):
    calls = _fake_sentence_transformers(monkeypatch, cached=False)

    embeddings.get_model()
    embeddings.get_model()

    assert calls == [{"local_files_only": True}, {}]  # cache miss, then one download, then reused

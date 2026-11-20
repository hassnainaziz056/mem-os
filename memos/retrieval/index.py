
"""FAISS-based semantic retrieval for MEM-OS."""

import numpy as np

from memos.retrieval.embeddings import embed_text, embed_texts

try:
    import faiss
except ImportError:  # e.g. Windows Application Control blocks the FAISS DLL
    faiss = None

VECTOR_SIZE = 384


class NumpyFlatIP:
    """Same exact search as faiss.IndexFlatIP (inner product over all vectors), in numpy.

    Used only when FAISS cannot be loaded. Gives the same scores; fine for the
    few thousand memories one project holds.
    """

    def __init__(self, dim: int):
        self.vectors = np.empty((0, dim), dtype=np.float32)

    @property
    def ntotal(self) -> int:
        return len(self.vectors)

    def add(self, vectors: np.ndarray) -> None:
        self.vectors = np.vstack([self.vectors, vectors.astype(np.float32)])

    def search(self, queries: np.ndarray, k: int):
        scores = queries @ self.vectors.T
        order = np.argsort(-scores, axis=1, kind="stable")[:, :k]
        return np.take_along_axis(scores, order, axis=1), order


def _new_index():
    return faiss.IndexFlatIP(VECTOR_SIZE) if faiss is not None else NumpyFlatIP(VECTOR_SIZE)


class SemanticIndex:
    def __init__(self, store):
        self.store = store
        self.index = _new_index()
        self.memory_ids = []
        self.rebuild()

    def rebuild(self):
        """Rebuild the index using active memories from SQLite."""
        memories = self.store.list_memories(status="active")

        self.index = _new_index()
        self.memory_ids = []

        if not memories:
            return

        vectors = embed_texts([memory["content"] for memory in memories])

        if vectors.shape != (len(memories), VECTOR_SIZE):
            raise ValueError("Embedding vectors have an unexpected shape")

        self.index.add(np.ascontiguousarray(vectors, dtype=np.float32))
        self.memory_ids = [memory["id"] for memory in memories]

    def add_memory(self, memory_id: int):
        """Add a new active memory to the index."""
        memory = self.store.get_memory(memory_id)

        if memory is None or memory["status"] != "active":
            return

        if memory_id in self.memory_ids:
            self.rebuild()
            return

        vector = embed_text(memory["content"]).reshape(1, -1)

        if vector.shape[1] != VECTOR_SIZE:
            raise ValueError("Embedding vector has an unexpected size")

        self.index.add(np.ascontiguousarray(vector, dtype=np.float32))
        self.memory_ids.append(memory_id)

    def search_with_scores(self, query: str, limit: int = 10):
        """Return active memories with their semantic similarity scores."""
        if not query or not query.strip():
            raise ValueError("Query cannot be empty")

        if limit <= 0 or self.index.ntotal == 0:
            return []

        query_vector = embed_text(query).reshape(1, -1)
        query_vector = np.ascontiguousarray(query_vector, dtype=np.float32)

        if query_vector.shape[1] != VECTOR_SIZE:
            raise ValueError("Query embedding has an unexpected size")

        scores, positions = self.index.search(
            query_vector,
            self.index.ntotal,
        )

        results = []

        for score, position in zip(scores[0], positions[0]):
            if position < 0:
                continue

            memory_id = self.memory_ids[position]
            memory = self.store.get_memory(memory_id)

            if memory is not None and memory["status"] == "active":
                results.append((memory, float(score)))

                if len(results) >= limit:
                    break

        return results

    def search(self, query: str, limit: int = 10):
        """Return active memories ranked by semantic similarity."""
        return [
            memory
            for memory, score in self.search_with_scores(query, limit)
        ]


"""Text embedding utilities for MEM-OS semantic retrieval."""

import numpy as np

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_model = None


def get_model():
    """Load the embedding model once, only when needed.

    The local cache is tried first (local_files_only), so a machine that already has the model
    makes no network request at all: MEM-OS stays offline and quiet. Only when the model is not
    cached yet is it downloaded, once, from the Hugging Face Hub.
    """
    global _model

    if _model is None:
        from sentence_transformers import SentenceTransformer

        try:
            _model = SentenceTransformer(MODEL_NAME, local_files_only=True)
        except OSError:  # not in the local cache yet: download it this one time
            _model = SentenceTransformer(MODEL_NAME)

    return _model


def embed_text(text: str) -> np.ndarray:
    """Convert one text into a normalized embedding vector."""
    if not text or not text.strip():
        raise ValueError("Text cannot be empty")

    vector = get_model().encode(
        text,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    return np.asarray(vector, dtype=np.float32)


def embed_texts(texts: list[str]) -> np.ndarray:
    """Convert multiple texts into normalized embedding vectors."""
    if not texts:
        return np.empty((0, 0), dtype=np.float32)

    if any(not text or not text.strip() for text in texts):
        raise ValueError("Texts cannot contain empty strings")

    vectors = get_model().encode(
        texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    return np.asarray(vectors, dtype=np.float32)

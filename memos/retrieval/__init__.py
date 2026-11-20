"""Relevance ranking used by the Handoff Builder.

This is the single plug-in point for semantic retrieval (owner: Hammad).
The contract any replacement must keep:

    rank(query: str, rows: list) -> list[float]

    - returns one score per row, in the same order as `rows`
    - 0.0 means "not related to the query"; higher means more related (max 1.0)
    - must be deterministic: same query and rows give the same scores

It uses embeddings (sentence-transformers, see embeddings.py) and falls back
to keyword matching when the model cannot be loaded.
"""
import re

STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "from", "into", "our", "use", "using",
    "add", "fix", "make", "continue", "finish", "work", "task", "then", "now", "are", "was",
}
_WORD = re.compile(r"[a-z0-9]+")


def terms(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if len(w) > 2 and w not in STOPWORDS}


def _matches(term: str, words: set[str]) -> bool:
    # "auth" matches "authentication" and "jwt" matches "jwt"; prefixes need 4+ letters
    return any(w == term or (len(term) >= 4 and (w.startswith(term) or term.startswith(w) and len(w) >= 4))
               for w in words)


# Cosine similarity below this counts as "not related" (score 0). Chosen from the fake
# project: on-topic memories score 0.17-0.49 (median 0.26-0.49), off-topic ones have a
# median of about 0.0 and a 95th percentile of 0.12-0.26.
SEMANTIC_CUTOFF = 0.25


def rank(query: str, rows: list) -> list[float]:
    """Semantic relevance of each row to the query (embeddings), keyword ranking if unavailable."""
    if not rows or not (query or "").strip():
        return [0.0] * len(rows)
    try:
        return semantic_rank(query, rows)
    except (ImportError, OSError):  # sentence-transformers missing or model not downloadable
        return keyword_rank(query, rows)


def semantic_rank(query: str, rows: list) -> list[float]:
    """Cosine similarity between the query and each row, clipped to 0..1, 0 below the cutoff."""
    from memos.retrieval.embeddings import embed_text, embed_texts

    sims = embed_texts([row["content"] for row in rows]) @ embed_text(query)
    return [round(float(s), 6) if s >= SEMANTIC_CUTOFF else 0.0 for s in sims.clip(0.0, 1.0)]


def keyword_rank(query: str, rows: list) -> list[float]:
    """Fraction of the query's terms that appear in each row's content."""
    q = terms(query or "")
    if not q:
        return [0.0] * len(rows)
    scores = []
    for row in rows:
        words = terms(row["content"])
        scores.append(sum(_matches(t, words) for t in q) / len(q))
    return scores

"""Relevance ranking used by the Handoff Builder.

This is the single plug-in point for semantic retrieval (owner: Hammad).
The contract any replacement must keep:

    rank(query: str, rows: list) -> list[float]

    - returns one score per row, in the same order as `rows`
    - 0.0 means "not related to the query"; higher means more related (max 1.0)
    - must be deterministic: same query and rows give the same scores

The current version is keyword based. An embeddings version only needs to
replace the body of `rank` (e.g. cosine similarity, clipped to 0..1).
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


def rank(query: str, rows: list) -> list[float]:
    """Fraction of the query's terms that appear in each row's content."""
    q = terms(query or "")
    if not q:
        return [0.0] * len(rows)
    scores = []
    for row in rows:
        words = terms(row["content"])
        scores.append(sum(_matches(t, words) for t in q) / len(q))
    return scores

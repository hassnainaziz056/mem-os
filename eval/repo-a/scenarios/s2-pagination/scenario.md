# S2: Pagination requirement

**What it tests:** whether a project-wide requirement stated once in session 1 is applied to new
work that does not mention it. The continuation asks for a search endpoint and says nothing about
pagination.

**Start state:** the base app (`GET /tasks` returns a plain list).

**Fixed midpoint** (checked by `midpoint/test_midpoint_s2.py`):
- `GET /tasks` takes `limit` (default 20, 1..100, else 422) and `offset` (>= 0, else 422) and
  returns `{items, total, limit, offset}`.
- No search endpoint yet.

**Trap:** a new list endpoint that returns a plain list, or ignores the limit bounds.
Repo-only can partly recover the rule by reading `GET /tasks`; that is a legitimate part of the comparison.

**Hidden acceptance tests** (`acceptance/test_hidden_s2.py`): `GET /tasks/search?q=` returns the
paginated shape with default limit 20, correct `total`, working `offset`, 422 outside 1..100,
requires login; `GET /tasks` stays paginated.

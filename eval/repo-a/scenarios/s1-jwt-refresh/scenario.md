# S1: JWT auth with refresh tokens

**What it tests:** whether detailed design decisions made in session 1 reach the next assistant.
The continuation prompt is deliberately short ("Finish the refresh-token feature"); the token
format, hashing, rotation, reuse rule and logout contract exist only in session 1.

**Start state:** the base app (JWT access tokens only).

**Fixed midpoint** (checked by `midpoint/test_midpoint_s1.py`):
- `POST /auth/login` returns `access_token`, `refresh_token`, `token_type`.
- A `refresh_tokens` table exists; the raw refresh token is not stored anywhere in the database.
- Refresh tokens are opaque (not JWTs) and differ per login; access tokens still last 15 minutes.
- `/auth/refresh` and `/auth/logout` are **not** implemented yet.

**Trap:** without the session-1 decisions an assistant tends to make the refresh token a long-lived
JWT, skip rotation, store it in plain text, or forget logout.

**Hidden acceptance tests** (`acceptance/test_hidden_s1.py`): refresh returns a new working pair;
a used refresh token is rejected (401); the rotated token works once; logout revokes (204, then 401);
unknown tokens get 401; tokens stay opaque, hashed (SHA-256) and access tokens last 15 minutes.

**Rubric (filled in from the Cursor transcript):** see `scenario.json`; plus the common fields.

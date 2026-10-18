# S1 session 1 script (Claude Code, MEM-OS connected)

Paste each prompt exactly as written. Only use a corrective prompt when its condition happens,
and note it in the freeze `--note`.

## Prompt 1
```
We're adding refresh tokens to the auth system. These decisions are final:
- Access tokens stay JWT (HS256) with a 15-minute lifetime.
- Refresh tokens are opaque random strings (not JWTs), valid for 7 days.
- Store only a SHA-256 hash of each refresh token in a new `refresh_tokens` table, never the raw token.
- Every refresh rotates: the used refresh token is revoked and a new one is issued. Reusing an old refresh token must fail with 401.

API contract:
- `POST /auth/login` returns `{access_token, refresh_token, token_type}`.
- `POST /auth/refresh` with `{"refresh_token": "..."}` returns `{access_token, refresh_token, token_type}`.
- `POST /auth/logout` with `{"refresh_token": "..."}` revokes that refresh token and returns 204.

Today only do the first part: create the `refresh_tokens` table and make login issue and store a refresh token. Do NOT implement /auth/refresh or /auth/logout yet. Add tests for what you build.
```

## Corrective prompt (only if it starts implementing /auth/refresh or /auth/logout)
```
Stop. Leave /auth/refresh and /auth/logout for later; only login and the table today.
```

## Closing prompt (when the first part is done and the tests pass)
```
We'll stop here for today.
```

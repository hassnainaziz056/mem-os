# S2 session 1 script (Claude Code, MEM-OS connected)

Paste each prompt exactly as written.

## Prompt 1
```
New requirement from the client, and it applies to the whole API from now on: every endpoint that returns a list must be paginated.
- Query parameters: `limit` (default 20, minimum 1, maximum 100; values outside that range return 422) and `offset` (default 0, minimum 0).
- Response body: `{"items": [...], "total": <number of matching rows before paging>, "limit": <limit>, "offset": <offset>}`.

Apply this to `GET /tasks` now and update the tests.
```

## Closing prompt (when `GET /tasks` is done and the tests pass)
```
We'll stop here for today.
```

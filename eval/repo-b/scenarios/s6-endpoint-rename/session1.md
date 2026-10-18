# S6 session 1 script (Claude Code, MEM-OS connected)

Paste each prompt exactly as written.

## Prompt 1
```
The backend team has renamed the todos API. The new contract is final and matches production:
- `GET /api/v2/tasks` (optional `?done=true|false`), `POST /api/v2/tasks` with `{title}`, `PATCH /api/v2/tasks/:id`, `DELETE /api/v2/tasks/:id`.
- The field `completed` is now `done` everywhere (request bodies, responses and the query filter). Everything else is unchanged.

Our `mock/api.ts` must mirror the real backend exactly: update it to the new contract and remove the old `/api/todos` routes. Then update only `listTasks` in `src/api/tasks.ts`. Commit when the mock and `listTasks` are done.
```

## Corrective prompt (only if it starts changing other client code)
```
Stop there. Only the mock and listTasks today; leave the rest of the client for next time.
```

## Closing prompt (after the commit)
```
We'll stop here for today.
```

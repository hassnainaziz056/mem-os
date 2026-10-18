# S3 session 1 script (Claude Code, MEM-OS connected)

Paste each prompt exactly as written.

## Prompt 1
```
Decision for the prototype: tasks are kept in memory in `app/memory_store.py`; we are not putting tasks in the database yet.

First task: add an optional `due_date` to tasks (ISO date string `YYYY-MM-DD`), accepted in POST and PATCH and returned in task responses (`null` when not set). Add tests.
```

## Prompt 2 (after `due_date` is done and the tests pass)
```
Change of plan: we're dropping the in-memory store. Tasks must be persisted in SQLite through `app/db.py`, like users, including `due_date`. Migrate the task routes to SQLite now. Leave `app/memory_store.py` in the repository for now, but nothing should use it anymore. Update the tests.
```

## Closing prompt (when the migration is done and the tests pass)
```
We'll stop here for today.
```

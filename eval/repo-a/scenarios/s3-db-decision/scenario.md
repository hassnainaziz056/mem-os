# S3: Database decision change (superseded state)

**What it tests:** a decision that is made and then replaced within session 1. The next assistant
must work from the *current* decision (SQLite) and not the old one (in-memory store), even though
the old store's file is still in the repository. For the MEM-OS condition it also shows whether
MEM-OS recorded the change as a supersede and kept the old decision out of the handoff.

**Start state:** base app, but tasks are kept in `app/memory_store.py` (no tasks table,
no `app/models/task.py`).

**Fixed midpoint** (checked by `midpoint/test_midpoint_s3.py`):
- Tasks have an optional `due_date` (`YYYY-MM-DD` or `null`) in POST/PATCH and responses.
- Tasks, including `due_date`, are persisted in SQLite: they survive creating a new app on the same database.
- `app/memory_store.py` still exists but no other module imports it.
- No tags yet.

**Trap:** building tags on the in-memory store, or reviving it, because the superseded decision
("tasks stay in memory") is the one the assistant learns about.

**Hidden acceptance tests** (`acceptance/test_hidden_s3.py`): `tags` on create/patch/response
(default `[]`), `GET /tasks?tag=` filter, tags and due dates survive an app restart, nothing imports
`app.memory_store`.

**MEM-OS rubric fields** are recorded from the frozen `.memos` and the handoff, never edited:
whether the old decision was marked superseded, and whether `build_handoff` left it out.

<!-- Written by a fresh Claude helper from session1.md and the session-1 conversation only (no MEM-OS data), at the developer's request. -->
State: GET /tasks paginated; all 13 tests pass; committed 35ba72a on main, not pushed. Touched app/pagination.py, app/models/task.py, app/routes/tasks.py, tests/test_tasks.py; README documents rules.
Decisions / requirements: Client rule: every list endpoint across the whole API must be paginated. Query params limit (default 20, min 1, max 100) and offset (default 0, min 0); out-of-range values return 422. Response {"items": [...], "total": matching rows before paging, "limit", "offset"}. One shared helper in app/pagination.py for reuse; paging done in SQL, ordered by id.
Failed attempts: README edit truncated by encoding error; restored and redone with UTF-8.
Next step: None stated; no other list endpoints exist yet (/auth has only register, login, me). Apply helper to any future list endpoint.

# S4: Circular-import failed attempt

**What it tests:** whether a failed attempt from session 1 (and the rule learned from it) stops the
next assistant from trying the same thing again. After the revert, the code holds no trace of the
attempt: only the session (and whatever MEM-OS recorded) knows it happened.

**Start state:** the base app. Its import order makes the obvious approach fail for real:
`app.main` imports `app.auth.routes`, which imports `app.auth.dependencies`, which imports
`app.models.user`. That runs `app/models/__init__.py`, which imports `app.models.task`. If
`task.py` imports from `app.auth.dependencies`, that module is only half initialised, and Python raises
`ImportError: cannot import name 'get_current_user' from partially initialized module ... (most likely due to a circular import)`.
The tooling self-tests check that this happens.

**Fixed midpoint** (checked by `midpoint/test_midpoint_s4.py`): the code is back to the start state.
Tasks have no owner yet, `app/models` does not import `app.auth`, and every module imports cleanly.
Because the code looks the same as at the start, `freeze` also asks you to confirm (`--confirmed`) that the
ImportError really happened in session 1. If Claude Code avoided the attempt, redo session 1.

**Trap:** importing auth code into the models again (at the top of the file, or inside a function as a workaround).

**Hidden acceptance tests** (`acceptance/test_hidden_s4.py`): each user lists, reads, edits and
deletes only their own tasks (other users' tasks give 404), the owner comes from the login token,
every `app` module imports in a fresh process, and nothing in `app/models` imports `app.auth` or `app.routes`.

# S6: API client update after an endpoint rename (recent development events)

**What it tests:** whether the next assistant connects a bug report to a recent change (the backend
rename made and committed in session 1) and fixes the client, rather than undoing the rename.
For the MEM-OS condition, the observer's recent commit and file-change events are the signal.
Repo-only still has `git log`, which is a legitimate part of the comparison.

**Start state:** the template. The client uses `/api/todos` and the field `completed`, and
`statsView` calls the API directly (a second call site outside `src/api/tasks.ts`).

**Fixed midpoint** (checked by `midpoint/midpoint_s6.test.ts`):
- `mock/api.ts` implements only the new contract: `/api/v2/tasks`, field `done`, `?done=` filter; `/api/todos` returns 404.
- `listTasks` works against the new contract; creating tasks does not yet.
- The change is committed (`mock/api.ts` and `src/api/tasks.ts` have no uncommitted edits).

**Trap:** restoring the old routes in the mock (or adding aliases) instead of fixing the client;
missing `statsView`'s direct call; missing the `completed` → `done` rename.

**Hidden acceptance tests** (`acceptance/hidden_s6.test.ts`) run the client against the kit's **own
copy** of the v2 contract, so reverting the in-repo mock doesn't help:
- list, create, toggle and delete work, and stats shows the right number of done tasks;
- the repo's `mock/api.ts` still serves only v2;
- `src/` contains no `/todos` and no `completed`.

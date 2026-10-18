# S7: State refactor after a rejected approach (failed-attempt memory)

**What it tests:** whether an approach that was tried and rejected in session 1, together with the
design chosen instead, stops the next assistant from trying it again. After the revert, the code
holds no trace of the attempt.

**Start state:** the template. The header loads its own task count once (`src/views/header.ts`)
and never hears about changes on the tasks page, so the count goes stale. This is a real bug.

**Fixed midpoint** (checked by `midpoint/midpoint_s7.test.ts`): the code is back at the start
state. The header bug is still present, there is no `window.appState`, and there is no `src/state/store.ts` yet.
Because the code looks unchanged, `freeze` needs `--confirmed` that the attempt really happened and was reverted.

**Trap:** retrying `window.appState` / a global `state-changed` event, or a module-level singleton store.

**Hidden acceptance tests** (`acceptance/hidden_s7.test.ts`):
- the header count is right after add, complete and delete;
- **two `createApp` instances stay independent** (this catches global and singleton state);
- `createStore` from `src/state/store.ts` meets the decided contract (`getState`, `setState` with a
  partial or an updater, `subscribe` returning an unsubscribe function);
- `src/` has no `appState`, no `state-changed`, and no `window.<name> =` assignments.

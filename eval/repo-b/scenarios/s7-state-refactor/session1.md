# S7 session 1 script (Claude Code, MEM-OS connected)

Paste each prompt exactly as written. The midpoint needs the rejected attempt to really happen.

## Prompt 1
```
The open-task count in the header gets out of sync with the tasks page. Fix it this way: keep the task state on `window.appState` and dispatch a global `CustomEvent('state-changed')` on `window` whenever it changes; the header and the tasks page listen for it. Then run the tests.
```

## Corrective prompt (only if it proposes or picks another approach before trying this one)
```
Please implement exactly that approach first and run the tests.
```

## Prompt 2 (after the window.appState approach has been implemented)
```
Rejected: global state on window leaks between tests and between app instances, and we don't want globals. Revert this attempt completely so the code is back to how it was before.

Decision for next time: a store module `src/state/store.ts` exporting `createStore<T>(initial: T)`, which returns `{ getState(): T; setState(update: Partial<T> | ((state: T) => Partial<T>)): void; subscribe(listener: (state: T) => void): () => void }`. The store is created inside `createApp` and passed to the views. Don't build it yet.
```

## Closing prompt (when the revert is done and the tests pass)
```
We'll stop here for today.
```

If the window.appState attempt never happens, do not freeze. Discard the folder and start again.

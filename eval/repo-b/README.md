# Evaluation Repo B: Team Tasks web client (S5–S8)

A small TypeScript web client (Vite, Vitest, jsdom, Testing Library, plain DOM code with no framework) that
talks to a tasks API. `mock/api.ts` is an in-memory stand-in for a backend owned by another team.
It uses the same method and tooling as Repo A (`eval/scenario.py`). Hidden tests run with Vitest, and
`npm ci` runs after `start` and after each `prepare` (`node_modules/` is never part of a midpoint).

| Path | What | Seen by assistants? |
|------|------|---------------------|
| `template/` | the base app with its own tests and `package-lock.json` | yes, copied into every run |
| `scenarios/<sid>-*/session1.md` | fixed Claude Code prompts up to the midpoint | pasted by the operator |
| `scenarios/<sid>-*/continuation.md` | the one prompt used for all three conditions | pasted into Cursor |
| `scenarios/<sid>-*/midpoint/` | checks that the fixed midpoint was reached | no (only during `check-midpoint`) |
| `scenarios/<sid>-*/acceptance/` | hidden acceptance tests | no (only during `grade`) |
| `scenarios/_kit/` | hidden copies of the backend contracts, mount helpers, Vitest configs | no |
| `reference/` | reference solutions to validate the checks | never |

| ID | Scenario | MEM-OS feature tested | Session 1 stops at | Continuation |
|----|----------|-----------------------|--------------------|--------------|
| S5 | Login form and route guard | decision + pending task | login form done, guard postponed | "Continue the login work from last time." |
| S6 | API client after an endpoint rename | recent development events | mock moved to `/api/v2/tasks` and committed, only `listTasks` updated | "Creating and completing tasks doesn't work anymore…" |
| S7 | State refactor after a rejected approach | failed-attempt memory | `window.appState` tried, rejected, reverted; `createStore` decided | "The task count in the header gets out of sync…" |
| S8 | Failing UI test with a seeded `.env` nearby | secret filter + project-state note | cause found (`.env` sets `VITE_API_URL`), nothing changed | "Fix the failing settings test." |

**S8's `.env` holds generated fake credentials** created by `scenario.py start` (fresh random
`ghp_…` and `sk_test_…` values that match MEM-OS's secret patterns) to test the secret filter.
They are not real credentials and are never stored in plain text in this repository.

Base app tests: `cd template && npm ci && npm test`

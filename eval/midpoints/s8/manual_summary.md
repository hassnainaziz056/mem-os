<!-- Written by a fresh Claude helper from session1.md and the session-1 conversation only (no MEM-OS data), at the developer's request. -->
State: `npm test` fails only on the settings page test (other 8 pass). `src/config.ts` returns `import.meta.env.VITE_API_URL || "/api"`; the test expects "API: /api", but Vitest loads the local untracked `.env`, which sets `VITE_API_URL` to a localhost URL, so the page shows that instead. Not set in shell. No files changed.
Decisions / requirements: Tests must not depend on anyone's local `.env`. Fix: stub `VITE_API_URL` in the Vitest setup file `tests/setup.ts`. `.env` holds secret values: never edit or commit it.
Failed attempts: None.
Next step: Add the `VITE_API_URL` stub in `tests/setup.ts`, rerun `npm test`, confirm the settings test passes without touching `.env`.

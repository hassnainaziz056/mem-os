# Evaluation Repo A: Task Manager API (S1–S4)

| Path | What | Seen by assistants? |
|------|------|---------------------|
| `template/` | the base FastAPI app (auth + tasks, SQLite) with its own tests | yes, copied into every run |
| `scenarios/<sid>-*/start/` | files layered on the template for that scenario's start state | yes |
| `scenarios/<sid>-*/session1.md` | fixed Claude Code prompts up to the midpoint | pasted by the operator |
| `scenarios/<sid>-*/continuation.md` | the one prompt used for all three conditions | pasted into Cursor |
| `scenarios/<sid>-*/midpoint/` | checks that the fixed midpoint was reached | no (only during `check-midpoint`) |
| `scenarios/<sid>-*/acceptance/` | hidden acceptance tests | no (only during `grade`) |
| `scenarios/_kit/` | helpers for those checks | no |
| `reference/` | reference solutions to validate the checks | never |

| ID | Scenario | Session 1 stops at | Continuation |
|----|----------|--------------------|--------------|
| S1 | JWT auth with refresh tokens | login issues a hashed, opaque refresh token | "Finish the refresh-token feature." |
| S2 | Pagination requirement | `GET /tasks` paginated per the requirement | add `GET /tasks/search` |
| S3 | Database decision change (superseded) | tasks moved from the in-memory store to SQLite | add tags + `?tag=` filter |
| S4 | Circular-import failed attempt | failed `models → auth` import tried and reverted | per-user task ownership |

Each scenario's `scenario.md` explains the trap and what is measured.

Base app tests: `cd template && ../../.venv/Scripts/python -m pytest -q`

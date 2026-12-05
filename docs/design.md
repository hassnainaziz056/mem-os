# MEM-OS Design Contract (v0.1)

This file is the shared contract between all three members. Change it only after the team agrees.

## Where data lives
Each project repository gets its own folder: `<repo>/.memos/memos.db` (SQLite). It should be added to `.gitignore`.

## Memory record (`memories` table)
| Field          | Type    | Notes |
|----------------|---------|-------|
| id             | INTEGER | primary key |
| type           | TEXT    | `decision` \| `task` \| `requirement` \| `error` \| `state_note` |
| content        | TEXT    | already passed through the secret filter |
| source         | TEXT    | who saved it, e.g. `claude-code`, `cursor`, `developer` |
| confidence     | TEXT    | `confirmed` \| `likely` \| `needs_review` |
| status         | TEXT    | `active` \| `superseded` \| `rejected` (failed review, kept as history); tasks may also be `done` |
| superseded_by  | INTEGER | id of the newer memory, or NULL |
| created_at     | TEXT    | ISO-8601 UTC |
| updated_at     | TEXT    | ISO-8601 UTC |

## Event record (`events` table)
| Field       | Type    | Notes |
|-------------|---------|-------|
| id          | INTEGER | primary key |
| kind        | TEXT    | `file_change` \| `commit` \| `branch_switch` \| `push` (the branch's online copy, e.g. `origin/main`, moved: commits are now on GitHub; `path` holds the ref; `git fetch` also counts) |
| path        | TEXT    | changed file path (nullable) |
| branch      | TEXT    | nullable |
| commit_hash | TEXT    | nullable |
| detail      | TEXT    | short free text, e.g. commit message |
| created_at  | TEXT    | ISO-8601 UTC |

## Tools exposed to coding assistants (MCP)
| Tool               | Purpose |
|--------------------|---------|
| `save_memory`      | save a decision / requirement / error / state note; can supersede an older memory |
| `add_task`         | add a pending task |
| `update_task`      | mark a task done/active or change its text |
| `supersede_memory` | mark an existing memory as replaced by a newer one of the same type |
| `list_review`      | list active memories with confidence `needs_review` |
| `resolve_review`   | approve (becomes `confirmed`, text can be corrected) or reject (status `rejected`) |
| `search_memory`    | find active memories related to a query (keyword now, embeddings later) |
| `recent_events`    | list the latest Git/file events |
| `build_handoff`    | produce the Markdown handoff brief for the next assistant |

## Validation rules (applied to every write tool)
Order: validation, then secret filter, then duplicate check, then storage. Failures return `Error: <reason>` so the assistant can fix the call.
- `type` must be one of the 5 types; tasks only through `add_task`.
- `confidence` must be `confirmed`, `likely` or `needs_review`.
- content: 3 to 2,000 characters after trimming (a memory is a note, not a pasted file).
- `source`: not empty, at most 50 characters.
- duplicates: same type and same text (ignoring case and spacing) as an active memory returns the existing id; nothing new is stored.
- supersede: the old memory must exist, be active, and have the same type; a memory cannot supersede itself.
- private keys block the save; other secrets are redacted (see `memos/security/secrets.py`).

## REST API (`memos api`, http://127.0.0.1:8765, docs at `/docs`)
Same rules as the MCP tools (both call `memos/service.py`). Errors are JSON `{"error": "..."}`.
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/health` | server status and project |
| GET | `/api/memories?type=&status=&confidence=` | list memories (`status=all` for every status) |
| GET | `/api/memories/{id}` | one memory |
| POST | `/api/memories` | save a memory: 201 created, 200 with `duplicate: true` |
| POST | `/api/memories/{id}/supersede` | body `{new_id}` |
| POST | `/api/tasks` | add a task |
| PATCH | `/api/tasks/{id}` | body `{status, content?}` |
| GET | `/api/review` | review queue |
| POST | `/api/review/{id}` | body `{action: approve\|reject, content?}` |
| GET | `/api/search?q=&limit=` | search active memories |
| GET | `/api/events?limit=` | development timeline; commit events also carry `online`: true (on the branch's online copy), false (not pushed yet), null (branch has no online copy) |
| GET | `/api/handoff?task=` | `{task, markdown}` |

Status codes: 400 bad input, 404 not found, 422 blocked (private key). Localhost only, no login.

## Handoff Builder (`memos/handoff/builder.py`)
Pipeline: select active memories, rank by relevance to the task, fit a token budget by priority, render Markdown with size stats.
- Budget: estimated as characters / 4. Automatic by default: the brief starts at 1500 tokens and grows in steps of 1500 (3000, 4500, 6000) until every current memory fits, never above 6000; the result reports `auto`, `step` and `ceiling`. An explicit `max_tokens` is used exactly. Exposed in MCP `build_handoff(task, max_tokens)`, REST `GET /api/handoff?task=&max_tokens=` (returns `markdown, chars, est_tokens, included, candidates`) and `memos handoff --max-tokens`.
- Priority when space runs out: 1 pending tasks, 2 errors / failed attempts, 3 decisions, 4 newest 3 state notes, 5 requirements, 6 grouped events, 7 needs_review (own section, marked unconfirmed). With a task given, unrelated errors, decisions and requirements, and older state notes, go last.
- Never included: superseded, rejected, done.
- Same input always gives the same brief (needed for fair evaluation).

## Retrieval contract (`memos/retrieval/rank`, owner: Hammad)
`rank(query: str, rows: list) -> list[float]`: one score per row, same order, 0.0 = unrelated, up to 1.0, deterministic.
The Handoff Builder only calls this function, so switching from keywords to embeddings means replacing its body and nothing else.

## Assistant integration (`memos/integrations.py`, `memos init`)
- One rules text, written to `CLAUDE.md` (inside `<!-- MEM-OS:BEGIN -->` / `<!-- MEM-OS:END -->`) and `.cursor/rules/mem-os.mdc` (`alwaysApply: true`).
- Routine taught: `build_handoff` at session start; save decisions, failed attempts (`error`) and requirements as they happen; before stopping, tasks plus one `state_note`; guesses as `needs_review`; no secrets, code or logs.
- MCP configs: `.mcp.json` (env `MEMOS_SOURCE=claude-code`) and `.cursor/mcp.json` (`MEMOS_SOURCE=cursor`), git-ignored because they hold machine paths.
- Source of a memory: explicit `source` (unless empty or `assistant`), else `MEMOS_SOURCE`, else the MCP client's reported name (`cursor*` -> `cursor`, `claude*code*` -> `claude-code`), else `assistant`.
- ChatGPT: `memos handoff --for chatgpt` adds instructions (follow decisions, end replies with "MEM-OS updates") and tells it to ask the developer, not call `search_memory`. Importing those updates automatically is future work.

## Owners
- Storage, supersede/confidence logic, retrieval: **Hammad**
- MCP/API tools, secret filter, Handoff Builder, integrations: **Hasnain**
- Git/file observer, event timeline, dashboard, evaluation repos: **Ali**

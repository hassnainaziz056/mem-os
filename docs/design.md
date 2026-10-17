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
| kind        | TEXT    | `file_change` \| `commit` \| `branch_switch` |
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

## Owners
- Storage, supersede/confidence logic, retrieval: **Hammad**
- MCP/API tools, secret filter, Handoff Builder, integrations: **Hasnain**
- Git/file observer, event timeline, dashboard, evaluation repos: **Ali**

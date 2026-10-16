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
| status         | TEXT    | `active` \| `superseded` (tasks may also be `done`) |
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
| Tool             | Purpose |
|------------------|---------|
| `save_memory`    | save a decision / requirement / error / state note; can supersede an older memory |
| `add_task`       | add a pending task |
| `update_task`    | mark a task done or change its text |
| `search_memory`  | find active memories related to a query (keyword now, embeddings later) |
| `recent_events`  | list the latest Git/file events |
| `build_handoff`  | produce the Markdown handoff brief for the next assistant |

## Owners
- Storage, supersede/confidence logic, retrieval: **Hammad**
- MCP/API tools, secret filter, Handoff Builder, integrations: **Hasnain**
- Git/file observer, event timeline, dashboard, evaluation repos: **Ali**

# Frozen midpoints

Written by `scenario.py freeze`, one folder per scenario, committed so every condition (and every
team member) continues from exactly the same midpoint:

| File | What |
|------|------|
| `midpoint.zip` | the session-1 folder: code, `.git/`, the `.memos/` MEM-OS really recorded, and for S8 the `.env` of generated fake credentials (`node_modules/` is never included) |
| `midpoint.json` | sha256 of the zip, git HEAD, read-only counts of memories/events, midpoint check results |
| `session1-transcript.*` | exported Claude Code transcript of session 1 |
| `manual_summary.md` | the developer's summary (max 150 words), written before looking at MEM-OS output |

Never edit a zip by hand: `prepare` refuses a zip whose sha256 differs from `midpoint.json`.

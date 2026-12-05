# MEM-OS dashboard (owner: Ali)

A static page (HTML + JavaScript, no build step) for viewing project memory. It talks only to the
REST API started by `memos api` (Hasnain, `memos/api/app.py`); it never opens the SQLite file.

Every other call carries `?project=<id>`, so each tab shows only the chosen project.

It is written for someone who has never seen MEM-OS: plain words ("failed attempts", "not sure yet"),
a short explanation on every tab, and events shown as sentences ("Edited `app/db.py`").

| Tab | Shows | API calls |
|-----|-------|-----------|
| All projects | Every project in `memos projects`, with counts; click one to show it (also the Project picker at the top); Remove takes one off the list after asking (memory is kept, Undo) | `GET /api/projects`, `DELETE /api/projects/<id>`, `POST /api/projects/<id>/restore` |
| Overview | Setup checklist (what is missing, with copy-paste commands), plain-English cards (what to do next, what not to try again, last change), counts, memory map (click a dot for a plain explanation), handoff flow, recent changes strip, how it works | `GET /api/memories`, `GET /api/review`, `GET /api/events?limit=6` |
| What it remembers | Notes by kind (decisions, tasks, rules, failed attempts, status notes), with a search box | `GET /api/memories?status=&confidence=`; kind and search filter in the browser |
| What changed | The observer's timeline, grouped by day | `GET /api/events?limit=500`; file/folder, branch and kind filters run in the browser |
| Needs your check | Notes saved as `needs_review`, with approve / discard | `GET /api/review`, `POST /api/review/{id}` with `{action: "approve" \| "reject", content?}` |
| Handoff brief | Exactly what the next assistant reads, with a Copy button | `GET /api/handoff?task=` |
| Help | Every word the dashboard uses explained (note, decision, commit, branch, MCP, …) and common questions | none |

## Run
Two terminals:
```bash
memos api                                               # API on http://127.0.0.1:8765, all projects
python -m http.server 5173 --bind 127.0.0.1 --directory dashboard
```
Open http://127.0.0.1:5173. For an API on another port: `http://127.0.0.1:5173/?api=http://127.0.0.1:9000`.

The page must be served over `http://localhost` or `http://127.0.0.1`: the API only accepts browser
requests from those origins, so opening `index.html` as a file will not work.

## Notes
- Approve marks a memory `confirmed` (you can correct its text first); Reject keeps it as history with
  status `rejected`. Both go through the API's validation and secret filter.
- The timeline shows the newest 500 events at most, then filters them. A server-side
  `?path=&branch=` on `/api/events` (using `memos.timeline.query.timeline`) would remove that limit.

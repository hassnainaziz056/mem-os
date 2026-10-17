# MEM-OS dashboard (owner: Ali)

A static page (HTML + JavaScript, no build step) for viewing project memory. It talks only to the
REST API started by `memos api` (Hasnain, `memos/api/app.py`); it never opens the SQLite file.

| Tab | API calls |
|-----|-----------|
| Memories | `GET /api/memories?type=&status=&confidence=` |
| Timeline | `GET /api/events?limit=500`; the file/folder, branch and limit filters run in the browser |
| Review queue | `GET /api/review`, `POST /api/review/{id}` with `{action: "approve" \| "reject", content?}` |

## Run
Two terminals:
```bash
memos --repo C:\path\to\your-project api                 # API on http://127.0.0.1:8765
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

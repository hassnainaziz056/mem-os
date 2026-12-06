# MEM-OS demo (about 8 minutes)

**Story:** Claude Code worked on *task ownership* in a small FastAPI app. It tried two approaches; both
failed and were reverted, and the developer set a rule ("models must not depend on auth"). The session
ended. Now a **brand-new Claude Code session** picks up the task with no chat history, only the repo
and MEM-OS. (Any MCP assistant works the same way; in the evaluation it was Antigravity.)
This is the real session 1 of evaluation scenario S4, not a staged one.

## Before the demo (5 min, once)
Run everything from the `mem-os` folder.

```powershell
python demo/reset_demo.py
```
Then open two terminals and keep them open:
```powershell
.venv\Scripts\python.exe -m memos.cli --repo C:\demo\task-api api
```
```powershell
.venv\Scripts\python.exe -m http.server 5173 --bind 127.0.0.1 --directory dashboard
```
Open http://127.0.0.1:5173 in a browser. Also open `C:\eval-runs\s4-memos-chat.md` in a tab as a
**backup** in case the live run is slow or fails (that is the same task done by Antigravity in the
evaluation).

To demo again: stop the API (Ctrl+C), run `reset_demo.py`, start the API again. The reset fails
with "being used by another process" while any `memos api` still has the demo folder open.

The project picker in the dashboard header lists every registered project. Before presenting,
remove the ones the audience should not see on the **Projects** tab (*Remove*, with *Undo*; their
memory is kept).

## The demo

### 1. The problem (30 s, slide)
> "When you switch AI assistants, the code moves with the repo, but the *why* does not: decisions,
> failed attempts, unfinished tasks, which facts are outdated. The next assistant repeats mistakes."

### 2. What session 1 left behind: the dashboard (1 min)
- **Overview tab:** the welcome cards *Do this next* (the open task), *Don't try this again* (the
  circular import) and *Last change*; then **What the next assistant will read**: 5 current
  memories, "+ 3 older memories were replaced", and the brief-size meter (about 400 of 1,500
  tokens). Scroll for the memory matrix, the memory map and "How it works".
- **Memory tab:** the rule *Models must not depend on the auth layer*, the failed attempt
  *circular import*, the open task and the status note. Point at **Saved by Claude Code** and the
  **Confirmed / Probably right** badge.
- Set **Show** to *Everything, including old ones*: all 8 memories, including the 3 that were
  replaced.
  > "Outdated facts are kept as history but never handed to the next assistant."
- **Timeline tab:** the diary kept by the Git/file observer, grouped by day: file edits and
  the *Revert* commit.

### 3. The handoff brief (1 min)
```powershell
.venv\Scripts\python.exe -m memos.cli --repo C:\demo\task-api handoff --task "Make tasks owned by the logged-in user"
```
> "This is what the next assistant reads first: about 500 tokens, only active memories,
> ranked for the task with local embeddings."

Optional, for assistants without MCP (ChatGPT):
```powershell
.venv\Scripts\python.exe -m memos.cli --repo C:\demo\task-api handoff --for chatgpt --out C:\demo\brief.md
```

### 4. Live: a new Claude Code session continues the task (2 to 4 min)
```powershell
python demo/live_handoff.py
```
Each step is printed as it happens. Point out:
- The **first** step is `MEM-OS build_handoff`, before it reads any code.
- It does **not** import `get_current_user` into the models (the failed attempt), and passes the owner
  from the route instead (the rule).
- At the end it saves memories back (`MEM-OS save_memory`, `update_task`). Refresh the dashboard:
  new memories **Saved by Claude Code (new session)**.
- `python demo/live_handoff.py antigravity` runs the same step with Antigravity, if its quota allows.
If it is slow or fails, show the backup `C:\eval-runs\s4-memos-chat.md`.

### 5. Secret filter + review queue (1 min)
```powershell
python demo/secret_and_review.py
```
- It sends a generated fake API key and a password. **Stored** shows `[REDACTED:openai_key]` and
  `DB_PASSWORD=[REDACTED]`. > "Secrets never reach the database."
- Dashboard, **Check** tab: the uncertain note is waiting. Click **Yes, this is right**,
  and it becomes *Confirmed*.

### 6. Results (1 min, slide)
24 runs: 8 scenarios × 3 conditions (repo only, manual summary, MEM-OS); Claude Code did session 1
and Antigravity continued every task.
- Hidden tests passed: **MEM-OS 64/65, manual summary 64/65, repo only 61/65**.
- MEM-OS matched a hand-written summary with no human writing it, and beat repo-only in S6, S7, S8.
- Secret filter: 0 of 2 planted fake secrets reached MEM-OS; the repo-only assistant's log held both.
- Honest limitation: in S3 the brief did not warn about a dead file, and the summary did.

## Likely questions
- **Does it need the internet / an API key?** No. Storage, embeddings and the brief are local;
  only the AI assistant itself is online.
- **Why not just write a summary?** It did as well as a human summary, without anyone writing one,
  and it keeps history, confidence and sources.
- **Which assistants?** Any MCP client (Claude Code, Cursor, Antigravity); ChatGPT through the
  Markdown export.

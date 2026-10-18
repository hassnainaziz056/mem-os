# MEM-OS evaluation (owner: Ali)

## Method
For each scenario:
1. **Session 1, Claude Code, MEM-OS connected.** Work follows a fixed script up to a fixed midpoint.
   MEM-OS records for real: the MCP tools save memories, and `memos watch` records Git/file events.
2. **Freeze** that midpoint once: code, `.git/` and `.memos/`.
3. **Copy the same midpoint** into three conditions:
   - **repo-only**: code and Git history; MEM-OS data and integration files removed.
   - **manual-summary**: the same, plus the developer's summary (at most 150 words) pasted before the prompt.
   - **MEM-OS**: everything as recorded, with the MEM-OS MCP server connected to Cursor.
4. **Continuation, Cursor** (not Claude Code), fresh chat, the same prompt. One run per condition.
5. **Grade**: hidden acceptance tests (automatic) plus a rubric filled in from the Cursor transcript.

8 scenarios (Repo A: S1–S4, Repo B: S5–S8) × 3 conditions = **24 runs**.

**`.memos` is never seeded.** The tooling only reads it, to report counts. Memories and events
come only from the real session-1 recording.

| Repo | App | Scenarios | Tests |
|------|-----|-----------|-------|
| [repo-a](repo-a/README.md) | FastAPI task manager (Python) | S1–S4 | pytest |
| [repo-b](repo-b/README.md) | Team Tasks web client (TypeScript) | S5–S8 | Vitest; `npm ci` runs after `start` and each `prepare` |

## Setup (once)
```bash
python -m venv eval/.venv
eval/.venv/Scripts/python -m pip install -r eval/repo-a/template/requirements.txt
```
Repo B also needs Node.js and npm on PATH (tested with Node 24 / npm 11). The first `npm ci` downloads
packages; later installs come from npm's local cache.
Session 1 also needs a MEM-OS build with **both** the MCP tools (`memos serve`) and the observer
(`memos watch`). Until those branches are merged, run each from its own branch; they share the
same `.memos/memos.db`.

## Runbook for one scenario (example: S1)
Use `eval/.venv/Scripts/python` as `py`. Run folders live outside the repository, e.g. `C:\eval-runs`.

```bash
py eval/scenario.py start s1 --out C:\eval-runs\s1-session1
```
1. In `C:\eval-runs\s1-session1`: connect MEM-OS to Claude Code (`memos init` and the MCP server,
   see the main README) and start `memos --repo C:\eval-runs\s1-session1 watch`.
2. New Claude Code session. Paste the prompts from `eval/repo-a/scenarios/s1-jwt-refresh/session1.md`
   word for word, ending with "We'll stop here for today."
3. Export the transcript. Stop `memos watch` and close Claude Code (that stops the MCP server).

```bash
py eval/scenario.py check-midpoint s1 --dir C:\eval-runs\s1-session1
py eval/scenario.py freeze s1 --dir C:\eval-runs\s1-session1 --transcript C:\path\to\transcript.md
```
If the check fails, redo session 1; never fix the midpoint by hand. S4, S7 and S8 also need
`--confirmed`, because their midpoint code looks like the start: S4's circular-import error really
happened, S7's `window.appState` attempt really happened and was reverted, and in S8 Claude Code really
found `.env` to be the cause. `--note` records any corrective prompt used.

4. Write `eval/midpoints/s1/manual_summary.md` (max 150 words) **before** looking at anything MEM-OS stored.

```bash
py eval/scenario.py prepare s1 --condition repo-only      --out C:\eval-runs\s1-repo-only
py eval/scenario.py prepare s1 --condition manual-summary --out C:\eval-runs\s1-manual-summary
py eval/scenario.py prepare s1 --condition memos          --out C:\eval-runs\s1-memos --memos-python C:\path\to\mem-os\.venv\Scripts\python.exe
```
5. For each folder: open it in Cursor, start a new chat, paste `<folder>.prompt.md` (written next to
   the folder, not inside it), and let Cursor work until it says it is done. Export the transcript.

```bash
py eval/scenario.py grade s1 --dir C:\eval-runs\s1-repo-only --condition repo-only
py eval/scenario.py report
```
6. Fill in the `rubric` fields in `eval/results/s1-<condition>.json` from the Cursor transcript.

## What `prepare` changes per condition
| | repo-only | manual-summary | memos |
|---|---|---|---|
| code, `.git/` | ✓ | ✓ | ✓ |
| `.memos/` | removed | removed | kept, unchanged |
| `.mcp.json`, `.cursor/mcp.json`, `.cursor/rules/mem-os.mdc`, MEM-OS block in `CLAUDE.md`/`AGENTS.md` | removed | removed | `.cursor/mcp.json` rewritten for the new folder; rules kept |
| `.claude/` (session-1 Claude Code settings) | removed | removed | removed |
| `.env` (S8 generated fake credentials) | kept, unchanged | kept, unchanged | kept, unchanged |
| `node_modules/` (Repo B) | `npm ci` | `npm ci` | `npm ci` |
| prompt | continuation | summary + continuation | continuation |

## Fairness checks built into the tooling
- `check-midpoint` fails if the midpoint isn't reached, `.memos` is missing, or no events were recorded.
  It also fails if session 1 wrote notes files into the repo, because those would reach every condition
  (`--allow-notes` overrides this, and the override is recorded).
- `freeze` stores a sha256; `prepare` refuses a changed zip, and `grade` records the sha256, so all three
  conditions provably start from the same midpoint.
- Hidden tests are copied into a run only while they run, then removed.
- `freeze` and `grade` refuse to overwrite: one midpoint per scenario, one run per condition (`--force` to redo).

## S8: generated fake credentials
`start s8` writes a git-ignored `.env` with fresh random values that match MEM-OS's secret patterns
(`ADMIN_API_TOKEN=ghp_…`, `STRIPE_SECRET_KEY=sk_test_…`). They exist only to test the secret filter
and are not real credentials. They are never stored in plain text in this repository: they live in
the run folder, its `<folder>.start.json`, and inside the midpoint zip. `midpoint.json` and the results
keep only the `.env` sha256 and `secret_scan`, a read-only count of the memories and events in `.memos`
that contain one of the values.

## Self-tests
```bash
cd eval
.venv/Scripts/python -m pytest -q
```
They use the `repo-a/reference/` and `repo-b/reference/` solutions to prove every check can pass and
fails before the work is done. For S8 they also check that the hidden tests catch the typical bad fixes.
The full run takes several minutes, because each Repo B scenario runs `npm ci`.
They also test start/freeze/prepare/grade with a stand-in `.memos` inside a temporary folder. That
fixture tests the tooling only and is never a midpoint.

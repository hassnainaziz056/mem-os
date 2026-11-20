# MEM-OS

Persistent project memory for continuing work across AI coding assistants (FYP, FAST NUCES Karachi).

Read [docs/design.md](docs/design.md) first. It is the shared contract for the team.

## Setup (each member)
```bash
git clone <repo-url> mem-os
cd mem-os
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -e ".[dev]"
pytest -q
```

## Use it on a project
```bash
memos --repo C:\path\to\your-project init
memos --repo C:\path\to\your-project watch      # record Git/file events until Ctrl+C
memos --repo C:\path\to\your-project timeline --path src/auth --branch main --limit 50
```
`init` creates the database and connects the project to both assistants:

| File | For | Commit it? |
|------|-----|------------|
| `CLAUDE.md` (MEM-OS block) | Claude Code: when to read and save memory | yes |
| `.cursor/rules/mem-os.mdc` | Cursor: the same rules, always on | yes |
| `.mcp.json` | Claude Code MCP config, labelled `claude-code` | no (machine paths, git-ignored) |
| `.cursor/mcp.json` | Cursor MCP config, labelled `cursor` | no (machine paths, git-ignored) |

Running `init` again is safe: unchanged files are left alone, other MCP servers in the config files are kept,
and text outside the MEM-OS block of an existing `CLAUDE.md` is never touched.

**Claude Code:** run `claude` inside the project and approve the `mem-os` server the first time.
`claude mcp list` should show `mem-os ... Connected`.

**Cursor:** open the project folder, go to Settings > MCP (Tools & Integrations) and turn on `mem-os` (10 tools).

Every memory records which assistant saved it: the label in the config, else the name the MCP client reports.

### Handoff without being told (Day 7 check)
1. In Claude Code: *"We'll use JWT for auth. Start the login endpoint, then stop."*
2. Open the same project in Cursor and only say: *"Continue the auth work."*
3. Pass = Cursor calls `build_handoff` on its own and follows the JWT decision.

### ChatGPT (no tools)
```bash
memos --repo C:\path\to\your-project handoff --task "finish auth" --for chatgpt --out handoff.md
```
Paste `handoff.md` into ChatGPT. It is told to end each reply with "MEM-OS updates" for you to save.

## REST API (for the dashboard)
```bash
memos --repo C:\path\to\your-project api --port 8765
```
Open http://127.0.0.1:8765/docs for interactive docs of every endpoint.
It only listens on 127.0.0.1 because it has no login; never expose it to a network.
The REST API and the MCP tools use the same rules (`memos/service.py`) and the same database.

## Code layout
| Folder              | What                                   | Owner   | Status |
|---------------------|----------------------------------------|---------|--------|
| `memos/storage/`    | SQLite memories + events, supersede    | Hammad  | v0.1 working |
| `memos/retrieval/`  | embeddings + vector search             | Hammad  | todo (keyword search for now) |
| `memos/service.py`  | shared rules for MCP + REST            | Hasnain | working |
| `memos/mcp/`        | MCP tools for assistants               | Hasnain | 10 tools |
| `memos/api/`        | REST API for the dashboard             | Hasnain | working |
| `memos/integrations.py` | assistant rules, MCP configs, ChatGPT export | Hasnain | working |
| `memos/security/`   | secret filter + validation             | Hasnain | 40/40 on test set |
| `memos/handoff/`    | Handoff Builder                        | Hasnain | v2: budget + ranking |
| `memos/observer/`   | Git/file watcher → events              | Ali     | v0.1 working (watchdog + GitPython) |
| `memos/timeline/`   | event timeline queries (`memos timeline`) | Ali  | v0.1 working |
| `dashboard/`        | memory/timeline viewer (uses REST API) | Ali     | working, see `dashboard/README.md` |
| `eval/`             | test repos + 8 handoff scenarios       | Ali (runs: all) | Repo A + B, S1-S8 runner, see `eval/README.md` |

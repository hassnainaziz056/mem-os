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
memos --repo C:\path\to\your-project watch      # record file changes (+ commits/branches if it uses Git) until Ctrl+C
memos --repo C:\path\to\your-project timeline --path src/auth --branch main --limit 50
```
`init` creates the database and connects the project to every supported assistant:

| File | For | Commit it? |
|------|-----|------------|
| `CLAUDE.md` (MEM-OS block) | Claude Code: when to read and save memory | yes |
| `AGENTS.md` (MEM-OS block) | the same rules for Antigravity, VS Code + Copilot, Kilo Code and OpenCode | yes |
| `.cursor/rules/mem-os.mdc`, `.agent/rules/mem-os.md` | Cursor and Antigravity: the same rules, always on | yes |
| `.mcp.json` | Claude Code MCP config, labelled `claude-code` | no (machine paths, git-ignored) |
| `.cursor/mcp.json` | Cursor MCP config, labelled `cursor` | no (machine paths, git-ignored) |
| `.vscode/mcp.json` | VS Code (GitHub Copilot agent mode), labelled `copilot` | no (machine paths, git-ignored) |
| `.kilo/kilo.json` | Kilo Code, labelled `kilo-code` | no (machine paths, git-ignored) |
| `opencode.json` (`mem-os` entry) | OpenCode, labelled `opencode` | no (machine paths, git-ignored) |

Running `init` again is safe: unchanged files are left alone, other MCP servers in the config files are kept,
and text outside the MEM-OS block of an existing `CLAUDE.md` is never touched.

**Claude Code:** run `claude` inside the project and approve the `mem-os` server the first time.
`claude mcp list` should show `mem-os ... Connected`.

**Cursor:** open the project folder, go to Settings > MCP (Tools & Integrations) and turn on `mem-os` (10 tools).

### Free assistants (no subscription)
MEM-OS is meant for developers who cannot pay for Claude Code or Cursor. Four free options work with it,
and they share one memory, so when one free allowance runs out you continue in the next:

| Assistant | Free how | Turn MEM-OS on |
|-----------|----------|----------------|
| Antigravity | free tier | `memos antigravity` once (see "Several projects") |
| VS Code + GitHub Copilot Free | monthly allowance; students get Pro free via GitHub Education | open `.vscode/mcp.json`, click **Start** above `mem-os`, then use Copilot Chat in **Agent** mode |
| VS Code + Kilo Code extension | free models ("Auto Free" in the model picker) | reload VS Code; approve the `mem-os` tools the first time (**Approve Always**) |
| OpenCode (terminal or desktop app) | open source; free models | run `opencode` in the project folder; `opencode mcp list` should show `mem-os connected`. OpenCode reads `opencode.json` only inside a Git repository, so run `git init` first if the folder is not one |

Copilot, Kilo Code and OpenCode read the rules from `AGENTS.md`. Free allowances and free models change
often; check the provider's page.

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

### Claude desktop app (chat, no copy-paste)
```bash
memos --repo C:\path\to\your-project claude-desktop
```
Adds this project's MCP server (`mem-os-<project>`) to the app's `claude_desktop_config.json`, found
automatically (or `--config PATH`). Only that entry changes; the old file is kept as `.bak`, and
`--remove` disconnects it. Quit Claude fully (tray icon > Quit) and reopen it. In a new chat either:
- ask about the project: Claude calls `build_handoff` itself (the tool says to call it first), or
- click **+** > `mem-os-<project>` > **MEM-OS: project brief**: the brief plus instructions are
  attached, so the chat always starts with the project's context (an MCP prompt; optional `task`).

While you work, Claude saves decisions, failed attempts and tasks with the same tools, labelled
`claude-desktop`. The chat app cannot edit code files itself.

### See the project as a graph (Obsidian)
```bash
memos --repo C:\path\to\your-project obsidian
```
Writes `.memos/vault/`: one Markdown note per memory, file, folder, commit and branch, joined by
`[[links]]` (a memory links to the files and commits it mentions, a file to its folder, a commit to
its branch and changed files, an old memory to the one that replaced it). In Obsidian choose
**Open folder as vault**, pick `.memos/vault`, then open **Graph view**; colours show the memory
kinds. `Project overview.md` lists the whole folder tree and `Handoff brief.md` is the brief, so an
assistant without MEM-OS tools can read the vault as plain Markdown.

**It keeps itself up to date:** while MEM-OS is running (the assistant's MCP server, `memos api` or
`memos watch`), every save refreshes the vault about 10 seconds later, so you never have to run the
command yourself; Obsidian shows the new notes on its own. Run `memos obsidian` only to refresh it
right now. Each refresh replaces only the notes MEM-OS wrote; your Obsidian settings stay. To turn
the automatic refresh off, set `MEMOS_AUTO_VAULT=0`. This is an export for
viewing, not a knowledge-graph engine: MEM-OS itself still stores memories in SQLite.

### Several projects
Every project keeps its own, separate memory in its own `.memos/memos.db`, and `memos init` points that
project's Claude Code and Cursor at that project only, so assistants never mix projects up. The
dashboard can show all of them: projects are listed in `~/.memos/projects.json` (`memos init`,
`memos api --repo` and `memos claude-desktop` add them; or by hand):
```bash
memos projects                                   # list
memos projects add C:\path\to\rag-app            # add a folder
memos projects remove rag-app                    # remove from the list (memory is kept)
```
The dashboard's Projects page can also remove a project (Remove button, with Undo).
Antigravity has one MCP server list for the whole computer, so it gets one shared server once:
```bash
memos antigravity            # adds `mem-os` running `memos serve --auto` (undo: --remove)
```
In `--auto` mode each call finds its project: the `project` setting the assistant passes (every
project's AGENTS.md, CLAUDE.md and `.agent/rules/mem-os.md` from `memos init` name it, rule 8), else
the folder the assistant has open (MCP roots), else the current folder; with none of these it asks
which project and lists them. A folder only counts as a project if it has `.memos/memos.db`.
Per-project servers (Claude Code, Cursor, Claude desktop) refuse a `project` other than their own.
Note: `eval/run_agy.py` and `demo/live_handoff.py antigravity` replace and then remove the `mem-os`
server; run `memos antigravity` again after using them.

## REST API (for the dashboard)
```bash
memos api --port 8765                                   # every listed project
memos --repo C:\path\to\your-project api --port 8765    # same, with this project as the default
```
Each route takes `?project=<id>` (ids from `GET /api/projects`); only listed projects can be opened.
`DELETE /api/projects/<id>` takes a project off the list (its `.memos` stays), and
`POST /api/projects/<id>/restore` undoes that; it only restores projects this API removed.
Open http://127.0.0.1:8765/docs for interactive docs of every endpoint.
It only listens on 127.0.0.1 because it has no login; never expose it to a network.
The REST API and the MCP tools use the same rules (`memos/service.py`) and the same database.

## Dashboard (for people, not assistants)
Two terminals, keep both open:
```bash
memos api
python -m http.server 5173 --bind 127.0.0.1 --directory dashboard
```
Open http://127.0.0.1:5173. Written for beginners: a setup checklist with copy-paste commands,
a welcome summary (what to do next, what not to try again, the last change), every project's notes, what changed, notes to check, the
handoff brief, and a Help tab that explains every word. Details: [dashboard/README.md](dashboard/README.md).

## Code layout
| Folder              | What                                   | Owner   | Status |
|---------------------|----------------------------------------|---------|--------|
| `memos/storage/`    | SQLite memories + events, supersede    | Hammad  | v0.1 working |
| `memos/retrieval/`  | embeddings + vector search             | Hammad  | working: sentence-transformers embeddings + cosine similarity, keyword fallback if the model can't load |
| `memos/service.py`  | shared rules for MCP + REST            | Hasnain | working |
| `memos/mcp/`        | MCP tools for assistants               | Hasnain | 10 tools |
| `memos/api/`        | REST API for the dashboard             | Hasnain | working |
| `memos/integrations.py` | assistant rules, MCP configs, ChatGPT export | Hasnain | working |
| `memos/security/`   | secret filter + validation             | Hasnain | 40/40 on test set |
| `memos/handoff/`    | Handoff Builder                        | Hasnain | v2: budget + ranking |
| `memos/observer/`   | Git/file watcher → events              | Ali     | working (watchdog + GitPython); folders without Git: file changes only |
| `memos/timeline/`   | event timeline queries (`memos timeline`) | Ali  | v0.1 working |
| `memos/export/`     | Obsidian vault export (`memos obsidian`, refreshed by itself after saves) | Hasnain | working |
| `dashboard/`        | memory/timeline viewer (uses REST API) | Ali     | working, see `dashboard/README.md` |
| `eval/`             | test repos + 8 handoff scenarios       | Ali (runs: all) | Repo A + B, S1-S8 runner, see `eval/README.md` |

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
memos --repo C:\path\to\your-project handoff --task "finish auth"
memos --repo C:\path\to\your-project handoff --out handoff.md   # Markdown for ChatGPT
```

## Connect to Claude Code and Cursor
Both assistants use the same MCP config. Put it in your project in two places:
- `<your-project>/.mcp.json` for Claude Code
- `<your-project>/.cursor/mcp.json` for Cursor

```json
{
  "mcpServers": {
    "mem-os": {
      "command": "C:\\path\\to\\mem-os\\.venv\\Scripts\\python.exe",
      "args": ["-m", "memos.cli", "--repo", "C:\\path\\to\\your-project", "serve"]
    }
  }
}
```
Use full absolute paths and double every backslash in JSON. Paths with spaces are fine.

**Claude Code:** run `claude` inside the project. The first time, it asks you to approve the `mem-os` server; say yes.
Check it with `claude mcp list`, which should show `mem-os ... ✓ Connected`.
(Alternative without a file: `claude mcp add mem-os -- <python.exe> -m memos.cli --repo <project> serve`.)

**Cursor:** open the project folder, go to Settings → MCP (Tools & Integrations), and turn on `mem-os`.
It should list 6 tools. In chat (Agent mode), ask: *"call build_handoff"*.

### Handoff test (Day 1 check)
1. In Claude Code: *"Use mem-os to save a decision: we use JWT for auth. Add a task: add refresh tokens."*
2. Close it, open the same project in Cursor: *"Call the mem-os build_handoff tool for the task 'continue auth'."*
3. Pass = Cursor shows the JWT decision and the refresh-token task.

## Code layout
| Folder              | What                                   | Owner   | Status |
|---------------------|----------------------------------------|---------|--------|
| `memos/storage/`    | SQLite memories + events, supersede    | Hammad  | v0.1 working |
| `memos/retrieval/`  | embeddings + vector search             | Hammad  | todo (keyword search for now) |
| `memos/mcp/`        | MCP tools for assistants               | Hasnain | v0.1 working |
| `memos/security/`   | secret filter                          | Hasnain | v0.1 regex |
| `memos/handoff/`    | Handoff Builder                        | Hasnain | v0.1 working |
| `memos/observer/`   | Git/file watcher → events              | Ali     | todo |
| `dashboard/`        | memory/timeline viewer                 | Ali     | todo |
| `eval/`             | test repos + 8 handoff scenarios       | all     | todo |

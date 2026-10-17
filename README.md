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

## Connect to Claude Code
```bash
claude mcp add mem-os -- C:\path\to\mem-os\.venv\Scripts\python.exe -m memos.cli --repo C:\path\to\your-project serve
```

## Connect to Cursor
Add to `<your-project>/.cursor/mcp.json`:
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
| `memos/mcp/`        | MCP tools for assistants               | Hasnain | 9 tools |
| `memos/api/`        | REST API for the dashboard             | Hasnain | working |
| `memos/security/`   | secret filter                          | Hasnain | v0.1 regex |
| `memos/handoff/`    | Handoff Builder                        | Hasnain | v0.1 working |
| `memos/observer/`   | Git/file watcher → events              | Ali     | todo |
| `dashboard/`        | memory/timeline viewer                 | Ali     | todo |
| `eval/`             | test repos + 8 handoff scenarios       | all     | todo |

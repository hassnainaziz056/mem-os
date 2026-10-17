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
memos --repo C:\path\to\your-project watch      # record Git/file events until Ctrl+C
memos --repo C:\path\to\your-project timeline --path src/auth --branch main --limit 50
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

## Code layout
| Folder              | What                                   | Owner   | Status |
|---------------------|----------------------------------------|---------|--------|
| `memos/storage/`    | SQLite memories + events, supersede    | Hammad  | v0.1 working |
| `memos/retrieval/`  | embeddings + vector search             | Hammad  | todo (keyword search for now) |
| `memos/mcp/`        | MCP tools for assistants               | Hasnain | v0.1 working |
| `memos/security/`   | secret filter                          | Hasnain | v0.1 regex |
| `memos/handoff/`    | Handoff Builder                        | Hasnain | v0.1 working |
| `memos/observer/`   | Git/file watcher → events              | Ali     | v0.1 working (watchdog + GitPython) |
| `memos/timeline/`   | event timeline queries (`memos timeline`) | Ali  | v0.1 working |
| `dashboard/`        | memory/timeline viewer                 | Ali     | todo |
| `eval/`             | test repos + 8 handoff scenarios       | all     | todo |

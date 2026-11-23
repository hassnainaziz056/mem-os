"""Demo: a new assistant session picks up a half-finished task, live, through MEM-OS.

Usage (from the mem-os folder):
    python demo/live_handoff.py                  # Claude Code CLI (default)
    python demo/live_handoff.py antigravity      # Antigravity CLI (agy), when its quota allows

The folder is C:\\demo\\task-api and the prompt is C:\\demo\\task-api.prompt.md (from reset_demo.py).
The assistant starts with no chat history: only the repo, the MEM-OS rules and the `mem-os` MCP
server. Each step is printed as it happens, so the audience sees it call build_handoff first.

Claude Code: `claude -p` with only the mem-os MCP server (--strict-mcp-config), tools
auto-approved, notes saved with source "claude-code (new session)". Model: CLAUDE_MODEL
(default: sonnet).
Antigravity: same as the evaluation's run_agy.py. Model: AGY_MODEL (default claude-sonnet-4-6).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from run_agy import AGY, MEMOS_PYTHON, connect_memos, disconnect_memos  # noqa: E402

FOLDER = Path(r"C:\demo\task-api")
LOG = FOLDER.with_name("task-api-demo.jsonl")


def show(kind: str, name: str, detail) -> None:
    text = detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)
    print(f"  {kind:7} {name} {text[:110]}", flush=True)


def summary(status: str, seconds: float, tokens, response: str) -> None:
    size = f", {tokens} tokens" if tokens else ""
    print(f"\n[{status}, {seconds:.0f}s{size}]\n\n{response[-2500:]}", flush=True)


def run_claude(prompt: str) -> None:
    claude = shutil.which("claude") or sys.exit("Claude Code CLI (`claude`) not found on PATH")
    cfg = {"mcpServers": {"mem-os": {
        "command": str(MEMOS_PYTHON), "args": ["-m", "memos.cli", "--repo", str(FOLDER), "serve"],
        "env": {"MEMOS_SOURCE": "claude-code (new session)", "MEMOS_REPO": str(FOLDER)}}}}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(cfg, f)
    cmd = [claude, "-p", prompt, "--model", os.environ.get("CLAUDE_MODEL", "sonnet"),
           "--output-format", "stream-json", "--verbose", "--mcp-config", f.name, "--strict-mcp-config",
           "--dangerously-skip-permissions"]
    try:
        for ev in stream(cmd):
            if ev.get("type") == "assistant":
                for part in ev.get("message", {}).get("content", []):
                    if part.get("type") == "tool_use":
                        name, args = part.get("name", ""), part.get("input") or {}
                        if name.startswith("mcp__mem-os__"):
                            show("MEM-OS", name.removeprefix("mcp__mem-os__"), args)
                        else:
                            show("tool", name, next((str(args[k]) for k in
                                 ("command", "file_path", "pattern", "path") if k in args), ""))
            elif ev.get("type") == "result":
                summary("ERROR" if ev.get("is_error") else "SUCCESS", ev.get("duration_ms", 0) / 1000,
                        None, ev.get("result") or "")
    finally:
        os.unlink(f.name)


def run_antigravity(prompt: str) -> None:
    disconnect_memos()
    connect_memos(FOLDER)
    cmd = [str(AGY), "-p", prompt, "--model", os.environ.get("AGY_MODEL", "claude-sonnet-4-6"),
           "--dangerously-skip-permissions", "--output-format", "stream-json"]
    try:
        for ev in stream(cmd):
            step = ev.get("step_update") or {}
            if step.get("step_type") == "tool" and step.get("state") in ("DONE", "ERROR"):
                info = step.get("tool_info") or {}
                params = info.get("parameters") or {}
                if params.get("ServerName") == "mem-os":
                    show("MEM-OS", params.get("ToolName"), params.get("Arguments") or {})
                else:
                    show("tool", info.get("name") or step.get("tool_name"), next(
                        (str(v) for k, v in params.items() if k.lower() in
                         ("commandline", "command", "absolutepath", "targetfile", "path", "query")), ""))
            if ev.get("event") == "result":
                res = ev["result"]
                summary(res.get("status"), res.get("duration_seconds", 0),
                        (res.get("usage") or {}).get("total_tokens"),
                        (res.get("response") or "") + (f"\n\nError: {res['error']}" if res.get("error") else ""))
    finally:
        disconnect_memos()


def stream(cmd: list[str]):
    """Run the assistant in the demo folder; save every line to LOG and yield the JSON events."""
    with LOG.open("w", encoding="utf-8") as log:
        p = subprocess.Popen(cmd, cwd=FOLDER, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace")
        for line in p.stdout:
            log.write(line)
            log.flush()
            try:
                ev = json.loads(line)
            except ValueError:
                if line.strip():
                    print("  !", line.strip()[:200], flush=True)
                continue
            if isinstance(ev, dict):
                yield ev
        p.wait()


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    assistant = sys.argv[1] if len(sys.argv) > 1 else "claude"
    if assistant not in ("claude", "antigravity"):
        sys.exit(__doc__)
    prompt = FOLDER.with_name("task-api.prompt.md").read_text(encoding="utf-8").strip()
    print(f"{'Claude Code' if assistant == 'claude' else 'Antigravity'}, new session in {FOLDER}\n"
          f"Prompt: {prompt}\n", flush=True)
    (run_claude if assistant == "claude" else run_antigravity)(prompt)


if __name__ == "__main__":
    main()

"""Demo: hand a half-finished task from Claude Code to Antigravity, live, through MEM-OS.

Usage (from the mem-os folder):
    python demo/live_handoff.py                       # C:\\demo\\task-api, with MEM-OS
    python demo/live_handoff.py C:\\demo\\task-api "Make tasks owned by the logged-in user..."

It connects the `mem-os` MCP server for the folder to the Antigravity CLI (same as the
evaluation's run_agy.py), sends one prompt, and prints each step as it happens so the audience
sees the assistant read the MEM-OS handoff first. Afterwards it removes `mem-os` from Antigravity.
Model: AGY_MODEL (default claude-sonnet-4-6, the model used for S7-S8).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from run_agy import AGY, connect_memos, disconnect_memos  # noqa: E402

DEFAULT_DIR = Path(r"C:\demo\task-api")
MODEL = os.environ.get("AGY_MODEL", "claude-sonnet-4-6")


def describe(step: dict) -> str | None:
    info = step.get("tool_info") or {}
    params = info.get("parameters") or {}
    if params.get("ServerName") == "mem-os":
        args = json.dumps(params.get("Arguments") or {}, ensure_ascii=False)
        return f"  MEM-OS  {params.get('ToolName')} {args[:110]}"
    detail = next((str(v) for k, v in params.items() if k.lower() in
                   ("commandline", "command", "absolutepath", "targetfile", "path", "query")), "")
    return f"  tool    {info.get('name') or step.get('tool_name')} {detail[:100]}"


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR
    prompt_file = folder.with_name(folder.name + ".prompt.md")
    prompt = sys.argv[2] if len(sys.argv) > 2 else prompt_file.read_text(encoding="utf-8").strip()
    print(f"Antigravity ({MODEL}) in {folder}\nPrompt: {prompt}\n")

    disconnect_memos()
    connect_memos(folder)
    log = folder.with_name(folder.name + "-demo-agy.jsonl").open("w", encoding="utf-8")
    try:
        p = subprocess.Popen([str(AGY), "-p", prompt, "--model", MODEL, "--dangerously-skip-permissions",
                              "--output-format", "stream-json"], cwd=folder, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for line in p.stdout:
            log.write(line)
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            step = ev.get("step_update") or {}
            if step.get("step_type") == "tool" and step.get("state") in ("DONE", "ERROR"):
                text = describe(step)
                if text:
                    print(text, flush=True)
            if ev.get("event") == "result":
                res = ev["result"]
                tokens = (res.get("usage") or {}).get("total_tokens")
                print(f"\n[{res.get('status')}, {res.get('duration_seconds', 0):.0f}s, {tokens} tokens]\n")
                print(res.get("response", "")[-2500:])
        p.wait()
    finally:
        log.close()
        disconnect_memos()


if __name__ == "__main__":
    main()

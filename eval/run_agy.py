"""Run one continuation with the Antigravity CLI (`agy`), no clicking needed.

Usage (from the mem-os folder, after `scenario.py prepare`):
    python eval/run_agy.py s5 repo-only
    python eval/run_agy.py s5 manual-summary
    python eval/run_agy.py s5 memos

What it does, the same way for every run:
- opens the prepared folder C:\\eval-runs\\<scenario>-<condition>
- memos only: gives Antigravity the MEM-OS rules (AGENTS.md, .agent/rules/mem-os.md) and
  connects the `mem-os` MCP server for that folder; other conditions run with mem-os removed
- sends <folder>.prompt.md as one prompt (`agy -p`), model Gemini 3.8 Flash (High), tool calls
  auto-approved (what a developer clicking "Accept" does), no follow-up prompts
- saves the full event log (<folder>-agy.jsonl) and the final reply (<folder>-chat.md)
- removes `mem-os` from Antigravity again afterwards
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

AGY = Path.home() / ".gemini" / "bin" / "agy.exe"
MODEL = os.environ.get("AGY_MODEL", "gemini-3.8-flash-high")  # set AGY_MODEL to use another model
RUNS = Path(r"C:\eval-runs")
MEMOS_PYTHON = Path(__file__).resolve().parents[1] / ".venv" / "Scripts" / "python.exe"
RULES_BLOCK = re.compile(r"<!-- MEM-OS:BEGIN.*?MEM-OS:END -->", re.S)


def agy(*args: str, cwd: Path | None = None, **kw) -> subprocess.CompletedProcess:
    return subprocess.run([str(AGY), *args], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", **kw)


def connect_memos(folder: Path) -> None:
    rules = RULES_BLOCK.search((folder / "CLAUDE.md").read_text(encoding="utf-8"))
    if not rules:
        sys.exit(f"No MEM-OS rules block in {folder / 'CLAUDE.md'}")
    (folder / "AGENTS.md").write_text(rules.group(0) + "\n", encoding="utf-8")
    (folder / ".agent" / "rules").mkdir(parents=True, exist_ok=True)
    (folder / ".agent" / "rules" / "mem-os.md").write_text(rules.group(0) + "\n", encoding="utf-8")
    r = agy("mcp", "add", "-e", "MEMOS_SOURCE=antigravity", "-e", f"MEMOS_REPO={folder}",
            "mem-os", str(MEMOS_PYTHON), "-m", "memos.cli", "--repo", str(folder), "serve")
    if r.returncode:
        sys.exit(f"agy mcp add failed: {r.stdout}{r.stderr}")


def disconnect_memos() -> None:
    agy("mcp", "remove", "mem-os")  # fine if it was not there


def final_text(log: str) -> str:
    """The `response` of the final `result` event in a stream-json log (falls back to the raw tail)."""
    for line in reversed(log.splitlines()):
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if isinstance(ev, dict) and ev.get("event") == "result":
            res = ev.get("result") or {}
            return f"[status: {res.get('status')}, turns: {res.get('num_turns')}]\n\n{res.get('response', '')}".strip()
    return log[-4000:]


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows console cannot print every character
    if len(sys.argv) != 3 or sys.argv[2] not in ("repo-only", "manual-summary", "memos"):
        sys.exit(__doc__)
    scenario, condition = sys.argv[1], sys.argv[2]
    folder = RUNS / f"{scenario}-{condition}"
    prompt_file = RUNS / f"{scenario}-{condition}.prompt.md"
    if not folder.is_dir() or not prompt_file.is_file():
        sys.exit(f"Prepare the run first: {folder} / {prompt_file} missing")
    prompt = prompt_file.read_text(encoding="utf-8").strip()

    disconnect_memos()
    if condition == "memos":
        connect_memos(folder)
    try:
        r = agy("-p", prompt, "--model", MODEL, "--dangerously-skip-permissions",
                "--output-format", "stream-json", cwd=folder)
    finally:
        disconnect_memos()

    log = (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
    (RUNS / f"{scenario}-{condition}-agy.jsonl").write_text(log, encoding="utf-8")
    reply = final_text(r.stdout or "")
    (RUNS / f"{scenario}-{condition}-chat.md").write_text(
        f"# {scenario} {condition}: Antigravity CLI run ({MODEL})\n\nPrompt file: {prompt_file.name}\n\n"
        f"Final reply:\n\n{reply}\n", encoding="utf-8")
    print(f"{scenario}/{condition}: agy exit {r.returncode}; log {scenario}-{condition}-agy.jsonl")
    print(reply[:1500])


if __name__ == "__main__":
    main()

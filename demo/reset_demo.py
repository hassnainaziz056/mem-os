"""Make a fresh demo folder C:\\demo\\task-api from the frozen S4 midpoint (a real Claude Code session 1).

Usage (from the mem-os folder; stop `memos api` for this folder first, it keeps the folder busy):
    python demo/reset_demo.py

The folder is what the evaluation's memos condition got, minus timeline noise from the evaluation
kit (_eval_midpoint/ and .pytest_cache/ events). Memories are untouched.
"""
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO = Path(r"C:\demo\task-api")
MEMOS_PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"


def main() -> None:
    for extra in (DEMO.with_name("task-api.prompt.md"), DEMO.with_name("task-api-demo-agy.jsonl"),
                  DEMO.with_name("task-api-demo.jsonl")):
        extra.unlink(missing_ok=True)
    if DEMO.exists():
        shutil.rmtree(DEMO)
    r = subprocess.run([str(ROOT / "eval" / ".venv" / "Scripts" / "python.exe"), str(ROOT / "eval" / "scenario.py"),
                        "prepare", "s4", "--condition", "memos", "--out", str(DEMO),
                        "--memos-python", str(MEMOS_PYTHON)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout + r.stderr)
    with sqlite3.connect(DEMO / ".memos" / "memos.db") as db:
        n = db.execute("DELETE FROM events WHERE path LIKE '_eval_midpoint%' OR path LIKE '.pytest_cache%' "
                       "OR path LIKE 'pytest-cache-files-%'").rowcount
    print(f"Demo ready in {DEMO} ({n} evaluation-kit events removed)")


if __name__ == "__main__":
    main()

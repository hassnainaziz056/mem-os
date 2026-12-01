"""The list of projects that use MEM-OS on this computer, so one dashboard can show them all.

Each project still keeps its own memory in <project>/.memos/memos.db; this file only remembers
where the projects are: ~/.memos/projects.json (or $MEMOS_HOME/projects.json).
`memos init`, `memos api` and `memos claude-desktop` add the project automatically;
`memos projects add|remove` manage the list by hand.
"""
import json
import os
import re
from pathlib import Path


def registry_path() -> Path:
    home = Path(os.environ["MEMOS_HOME"]) if os.environ.get("MEMOS_HOME") else Path.home() / ".memos"
    return home / "projects.json"


def _load() -> list[dict]:
    path = registry_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "[]")
    except json.JSONDecodeError:
        raise SystemExit(f"{path} is not valid JSON; fix or delete it.")
    return [p for p in data if isinstance(p, dict) and p.get("id") and p.get("path")]


def _save(projects: list[dict]) -> None:
    path = registry_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(projects, indent=2) + "\n", encoding="utf-8")


def _same(a: str | Path, b: str | Path) -> bool:
    return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))


def list_projects() -> list[dict]:
    """[{id, name, path}] in the order they were added."""
    return _load()


def find(key: str) -> dict | None:
    """A project by id, or by its folder path."""
    projects = _load()
    return next((p for p in projects if p["id"] == key), None) or next(
        (p for p in projects if _same(p["path"], key)), None)


def register(repo: str | Path) -> dict:
    """Add a project folder (no-op if already listed). Returns its entry."""
    repo = Path(repo).resolve()
    projects = _load()
    for p in projects:
        if _same(p["path"], repo):
            return p
    base = re.sub(r"[^a-z0-9]+", "-", repo.name.lower()).strip("-") or "project"
    taken = {p["id"] for p in projects}
    pid, n = base, 2
    while pid in taken:
        pid, n = f"{base}-{n}", n + 1
    entry = {"id": pid, "name": repo.name, "path": str(repo)}
    _save(projects + [entry])
    return entry


def unregister(key: str) -> dict | None:
    """Remove a project from the list (its .memos folder is left alone)."""
    target = find(key)
    if target:
        _save([p for p in _load() if p["id"] != target["id"]])
    return target

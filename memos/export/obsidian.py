"""Export project memory as an Obsidian vault: plain Markdown notes joined by [[links]].

Every memory, file, folder, commit and branch becomes one note. Links connect:
  memory -> the files, folders and commits its text mentions, its kind (Decisions, Tasks, ...)
            and the note that replaced it
  file   -> its folder -> parent folder -> ... -> "Project overview"
  commit -> its branch and the files it changed
Obsidian's Graph view draws these links, so a person can see how the project fits together. The
same notes are ordinary Markdown, so any assistant (ChatGPT, Claude, ...) can read them too.

Read-only on the database. It writes only inside the vault folder (default: .memos/vault, which
the observer ignores), and on every export it replaces the notes it wrote the previous time.
Memory text and commit messages were already passed through the secret filter when saved.
"""
import json
import re
import shutil
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from memos.handoff.builder import build_handoff_report
from memos.storage.db import Store

MARKER = ".memos-vault"  # lists what the last export wrote; its presence means "this folder is ours"
GENERATED_DIRS = ("memories", "files", "commits", "branches")
OVERVIEW = "Project overview"
BRIEF = "Handoff brief"
MAX_TRACKED_FILES = 400  # bigger projects: only files that changed, are mentioned, or were committed
MAX_COMMITS = 50
EVENT_WINDOW = 2000
RECENT_CHANGES = 10

KINDS = {  # memory type -> (hub note, one item, what it means)
    "decision": ("Decisions", "Decision", "Choices that were made, and why. Follow them."),
    "task": ("Tasks", "Task", "Work that still has to be done, or was finished."),
    "requirement": ("Rules", "Rule", "Things the project must always do or never do."),
    "error": ("Failed attempts", "Failed attempt", "Approaches that did not work. Do not try them again."),
    "state_note": ("Status notes", "Status note", "Where the work stands: what is half-done, what works, what is broken."),
}
STATUS = {"active": "current", "superseded": "replaced", "done": "finished", "rejected": "rejected"}
COLORS = [  # Graph view colour groups, written only if the vault has no graph settings yet
    ("tag:#memos/decision", 0xE0A526), ("tag:#memos/task", 0x3B82F6), ("tag:#memos/requirement", 0x8B5CF6),
    ("tag:#memos/error", 0xDC2626), ("tag:#memos/state_note", 0x10B981), ("path:commits", 0x6B7280),
    ("path:branches", 0x0EA5E9), ("path:files", 0x9CA3AF),
]

_BAD_CHARS = re.compile(r'[\\:*?"<>|#^\[\]]')  # not allowed in Windows file names or Obsidian links
_TOKEN = re.compile(r"[\w.\-/\\]+")
_HASH = re.compile(r"\b[0-9a-f]{7,40}\b")


@dataclass
class VaultResult:
    path: Path
    memories: int
    files: int
    folders: int
    commits: int
    branches: int


def _safe(name: str) -> str:
    return _BAD_CHARS.sub("_", name).strip().rstrip(". ") or "_"


def _link(target: str, label: str | None = None) -> str:
    return f"[[{target}|{label}]]" if label and label != target else f"[[{target}]]"


def _yaml(fields: dict) -> str:
    """Front matter; json.dumps gives valid YAML strings for any text."""
    lines = [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in fields.items()]
    return "---\n" + "\n".join(lines) + "\n---\n"


def _day(iso: str | None) -> str:
    return (iso or "")[:16].replace("T", " ")


class _Vault:
    def __init__(self, store: Store, out: Path):
        self.store, self.out = store, out
        self.written: list[str] = []

    # ---- names -------------------------------------------------------------------
    @staticmethod
    def memory_note(m) -> str:
        words = " ".join(str(m["content"]).split()[:6])
        title = _safe(words.replace("/", " "))[:48].rstrip(". ")
        return f"memories/M{m['id']} {KINDS.get(m['type'], ('', m['type']))[1]} - {title}"

    @staticmethod
    def file_note(path: str) -> str:
        # Obsidian hides names that start with "." (.github, .gitignore), so those get a "_" in front
        return "files/" + "/".join(("_" if p.startswith(".") else "") + _safe(p) for p in path.split("/"))

    @staticmethod
    def commit_note(sha: str) -> str:
        return f"commits/{sha[:7]}"

    @staticmethod
    def branch_note(branch: str) -> str:
        return "branches/" + "/".join(_safe(p) for p in branch.split("/"))

    def parent_link(self, path: str, folders: set[str]) -> str:
        parent = str(PurePosixPath(path).parent)
        return _link(self.file_note(parent), parent + "/") if parent in folders else _link(OVERVIEW)

    def write(self, note: str, text: str) -> None:
        target = self.out / (note + ".md")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        if "/" not in note:
            self.written.append(note + ".md")


# ---- gathering ---------------------------------------------------------------------
def _git_repo(repo: Path):
    try:
        from git import Repo
        return Repo(repo)
    except Exception:  # noqa: BLE001 - not a Git repository, or GitPython missing
        return None


def _tracked_files(git) -> list[str]:
    try:
        return [p for p in git.git.ls_files().splitlines() if p]
    except Exception:  # noqa: BLE001
        return []


def _commit_files(git, sha: str) -> list[str]:
    try:
        return [p.replace("\\", "/") for p in git.commit(sha).stats.files if "=>" not in p]
    except Exception:  # noqa: BLE001 - commit no longer exists (rebased away), shallow clone, ...
        return []


def _folders_of(paths) -> set[str]:
    folders = set()
    for p in paths:
        for parent in PurePosixPath(p).parents:
            if str(parent) != ".":
                folders.add(str(parent))
    return folders


def _mentions(text: str, known: set[str]) -> list[str]:
    """Files or folders from `known` that appear word-for-word in `text`, in order of first use."""
    found = []
    for raw in _TOKEN.findall(text.replace("\\", "/")):
        tok = raw.removeprefix("./").rstrip("./,")
        # a bare word ("app", "tests") is ordinary English unless written as a path: "app/" or "main.py"
        if "/" not in tok and "." not in tok and not raw.endswith("/"):
            continue
        if tok in known and tok not in found:
            found.append(tok)
    return found


def _prepare(out: Path) -> None:
    """Remove what the previous export wrote; refuse to touch a folder MEM-OS did not create."""
    marker = out / MARKER
    if out.exists() and any(out.iterdir()):
        if not marker.exists():
            raise ValueError(f"{out} is not empty and was not created by `memos obsidian`; choose another --out folder")
        for name in GENERATED_DIRS:
            shutil.rmtree(out / name, ignore_errors=True)
        try:
            previous = json.loads(marker.read_text(encoding="utf-8")).get("notes", [])
        except ValueError:
            previous = []
        for name in previous:
            (out / name).unlink(missing_ok=True)
    out.mkdir(parents=True, exist_ok=True)


# ---- export ------------------------------------------------------------------------------
def export_vault(store: Store, out: str | Path | None = None) -> VaultResult:
    """Write (or refresh) the vault; returns where it is and how many notes of each kind it has."""
    out = Path(out).resolve() if out else store.repo / ".memos" / "vault"
    _prepare(out)
    git = _git_repo(store.repo)
    try:
        return _export(store, out, git)
    finally:
        if git is not None:
            git.close()  # GitPython keeps `git cat-file` helpers running; Windows would keep files locked


def _export(store: Store, out: Path, git) -> VaultResult:
    v = _Vault(store, out)

    memories = sorted(store.list_memories(status=None), key=lambda m: m["id"])
    events = store.recent_events(EVENT_WINDOW)  # newest first

    # commits (newest first, unique) and the files each one changed
    commits: dict[str, dict] = {}
    for e in events:
        if e["kind"] == "commit" and e["commit_hash"] and e["commit_hash"] not in commits and len(commits) < MAX_COMMITS:
            commits[e["commit_hash"]] = {"message": e["detail"] or "", "branch": e["branch"], "at": e["created_at"],
                                         "files": _commit_files(git, e["commit_hash"]) if git else []}

    # which files and folders get a note
    tracked = _tracked_files(git) if git else []
    touched = [e["path"] for e in events if e["kind"] == "file_change" and e["path"]]
    committed = [p for c in commits.values() for p in c["files"]]
    big = len(tracked) > MAX_TRACKED_FILES
    candidates = set(tracked) | set(touched) | set(committed)
    known = candidates | _folders_of(candidates)
    mentioned = {m["id"]: _mentions(m["content"], known) for m in memories}
    files = (set() if big else set(tracked)) | set(touched) | set(committed)
    files |= {p for ps in mentioned.values() for p in ps if p in candidates}
    folders = _folders_of(files) | {p for ps in mentioned.values() for p in ps if p not in candidates}
    files -= folders

    def commit_mentions(text: str) -> list[str]:
        return [sha for h in dict.fromkeys(_HASH.findall(text)) for sha in commits if sha.startswith(h)][:5]

    mem_commits = {m["id"]: commit_mentions(m["content"]) for m in memories}
    by_id = {m["id"]: m for m in memories}
    replaces = defaultdict(list)
    for m in memories:
        if m["superseded_by"]:
            replaces[m["superseded_by"]].append(m["id"])
    mentioned_in = defaultdict(list)  # file/folder/commit note -> memory notes
    for m in memories:
        for p in mentioned[m["id"]]:
            mentioned_in[v.file_note(p)].append(m)
        for sha in mem_commits[m["id"]]:
            mentioned_in[v.commit_note(sha)].append(m)

    # ---- memories
    for m in memories:
        hub, one, _ = KINDS.get(m["type"], (m["type"], m["type"], ""))
        status = STATUS.get(m["status"], m["status"])
        lines = [_yaml({"id": m["id"], "kind": one, "status": status, "confidence": m["confidence"],
                        "saved_by": m["source"], "created": m["created_at"],
                        "tags": [f"memos/{m['type']}", f"memos/{status}"]}),
                 f"# {one} #{m['id']}" + ("" if m["status"] == "active" else f" ({status})"), "",
                 m["content"], "",
                 f"- Kind: {_link(hub)}",
                 f"- Status: {status} · confidence: {m['confidence']} · saved by {m['source']} on {_day(m['created_at'])}"]
        if m["superseded_by"] and m["superseded_by"] in by_id:
            lines.append(f"- Replaced by: {_link(v.memory_note(by_id[m['superseded_by']]))} "
                         "(this note is history; do not rely on it)")
        if replaces[m["id"]]:
            lines.append("- Replaces: " + ", ".join(_link(v.memory_note(by_id[i])) for i in replaces[m["id"]]))
        if mentioned[m["id"]]:
            lines.append("- Files: " + ", ".join(_link(v.file_note(p), p + ("/" if p in folders else ""))
                                                 for p in mentioned[m["id"]]))
        if mem_commits[m["id"]]:
            lines.append("- Commits: " + ", ".join(_link(v.commit_note(s), s[:7]) for s in mem_commits[m["id"]]))
        v.write(v.memory_note(m), "\n".join(lines) + "\n")

    # ---- kind hubs
    for type_, (hub, _, meaning) in KINDS.items():
        current = [m for m in memories if m["type"] == type_ and m["status"] == "active"]
        old = [m for m in memories if m["type"] == type_ and m["status"] != "active"]
        lines = [_yaml({"tags": ["memos/hub"]}), f"# {hub}", "", meaning, "", f"Part of {_link(OVERVIEW)}.", "",
                 "## Current"] + ([f"- {_link(v.memory_note(m))}" for m in current] or ["- (none)"])
        if old:
            lines += ["", "## History (replaced, finished or rejected)"]
            lines += [f"- {_link(v.memory_note(m))} ({STATUS.get(m['status'], m['status'])})" for m in old]
        v.write(hub, "\n".join(lines) + "\n")

    # ---- files and folders
    changes = defaultdict(list)
    for e in events:
        if e["kind"] == "file_change" and e["path"] in files and len(changes[e["path"]]) < RECENT_CHANGES:
            changes[e["path"]].append(e)
    changed_by = defaultdict(list)
    for sha, c in commits.items():
        for p in c["files"]:
            changed_by[p].append(sha)
    children = defaultdict(list)
    for p in sorted(files | folders):
        children[str(PurePosixPath(p).parent)].append(p)

    def mentions_section(note: str) -> list[str]:
        ms = mentioned_in.get(note, [])
        return ["", "## Notes that mention it"] + [f"- {_link(v.memory_note(m))}" for m in ms] if ms else []

    for p in sorted(files):
        note = v.file_note(p)
        gone = not (store.repo / p).exists()
        lines = [_yaml({"path": p, "tags": ["memos/file"] + (["memos/deleted"] if gone else [])}),
                 f"# {p}", "", f"- In: {v.parent_link(p, folders)}"]
        if gone:
            lines.append("- This file no longer exists in the project.")
        lines += mentions_section(note)
        if changed_by[p]:
            lines += ["", "## Commits that changed it"]
            lines += [f"- {_link(v.commit_note(s), s[:7])} {commits[s]['message']}" for s in changed_by[p]]
        if changes[p]:
            lines += ["", "## Recent changes"]
            lines += [f"- {_day(e['created_at'])} {e['detail'] or 'changed'}" + (f" on {e['branch']}" if e["branch"] else "")
                      for e in changes[p]]
        v.write(note, "\n".join(lines) + "\n")

    for p in sorted(folders):
        note = v.file_note(p)
        lines = [_yaml({"path": p + "/", "tags": ["memos/folder"]}), f"# {p}/", "", f"- In: {v.parent_link(p, folders)}"]
        lines += mentions_section(note)
        lines += ["", "## Contains"] + [f"- {_link(v.file_note(c), PurePosixPath(c).name + ('/' if c in folders else ''))}"
                                        for c in children[p]]
        v.write(note, "\n".join(lines) + "\n")

    # ---- commits and branches
    branches = defaultdict(list)
    for e in events:
        if e["branch"]:
            branches[e["branch"]]  # every branch seen, even without commits
    for sha, c in commits.items():
        if c["branch"]:
            branches[c["branch"]].append(sha)
        lines = [_yaml({"commit": sha, "tags": ["memos/commit"]}), f"# Commit {sha[:7]}", "", c["message"], "",
                 f"- When: {_day(c['at'])}"]
        if c["branch"]:
            lines.append(f"- Branch: {_link(v.branch_note(c['branch']), c['branch'])}")
        if c["files"]:
            lines.append("- Files changed: " + ", ".join(_link(v.file_note(p), p) for p in c["files"] if p in files))
        lines += mentions_section(v.commit_note(sha))
        v.write(v.commit_note(sha), "\n".join(lines) + "\n")
    for b, shas in branches.items():
        lines = [_yaml({"branch": b, "tags": ["memos/branch"]}), f"# Branch {b}", "", f"Part of {_link(OVERVIEW)}.", ""]
        lines += ["## Commits (newest first)"] + ([f"- {_link(v.commit_note(s), s[:7])} {commits[s]['message']}" for s in shas]
                                                  or ["- (none recorded)"])
        v.write(v.branch_note(b), "\n".join(lines) + "\n")

    # ---- handoff brief and overview
    brief = build_handoff_report(store)
    v.write(BRIEF, f"Back to {_link(OVERVIEW)}. This is what the next AI assistant reads when it takes over.\n\n"
                   + brief.markdown + "\n")

    def tree(parent: str, depth: int) -> list[str]:
        out_lines = []
        for c in children[parent]:
            name = PurePosixPath(c).name + ("/" if c in folders else "")
            out_lines.append("  " * depth + f"- {_link(v.file_note(c), name)}")
            if c in folders:
                out_lines += tree(c, depth + 1)
        return out_lines

    counts = {t: sum(1 for m in memories if m["type"] == t and m["status"] == "active") for t in KINDS}
    lines = [_yaml({"tags": ["memos/hub"]}), f"# {store.repo.name}", "",
             "Exported by MEM-OS. Open this folder in Obsidian (Open folder as vault), then Graph view.",
             "Colours: decisions yellow, tasks blue, rules purple, failed attempts red, status notes green, "
             "files grey, commits dark grey, branches light blue.", "",
             "## What MEM-OS remembers"]
    lines += [f"- {_link(hub)}: {counts[t]} current. {meaning}" for t, (hub, _, meaning) in KINDS.items()]
    lines += [f"- {_link(BRIEF)}: the short summary the next assistant reads.", "", "## Branches"]
    lines += [f"- {_link(v.branch_note(b), b)}" for b in sorted(branches)] or ["- (none recorded)"]
    lines += ["", "## Project structure"]
    if big:
        lines.append(f"Large project ({len(tracked)} files): showing only files that changed, were committed or are "
                     "mentioned in a note.")
    lines += tree(".", 0) or ["- (no files recorded yet)"]
    v.write(OVERVIEW, "\n".join(lines) + "\n")

    # ---- Graph view colours (only if the user has no graph settings yet)
    graph = out / ".obsidian" / "graph.json"
    if not graph.exists():
        graph.parent.mkdir(exist_ok=True)
        graph.write_text(json.dumps({"colorGroups": [{"query": q, "color": {"a": 1, "rgb": rgb}} for q, rgb in COLORS]},
                                    indent=2), encoding="utf-8")
    (out / MARKER).write_text(json.dumps({"notes": v.written}, indent=2), encoding="utf-8")
    return VaultResult(out, len(memories), len(files), len(folders), len(commits), len(branches))

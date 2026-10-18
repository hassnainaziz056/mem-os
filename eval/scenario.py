"""MEM-OS evaluation runner (owner: Ali). Method and runbook: eval/README.md.

  start           copy a scenario's start state into a new Git repo (no .memos)
  [session 1]     Claude Code with MEM-OS (MCP + `memos watch`) until the fixed midpoint  (manual)
  check-midpoint  verify the fixed midpoint was reached and MEM-OS really recorded
  freeze          zip that midpoint (code, .git, .memos) once
  prepare         unzip the SAME midpoint as repo-only / manual-summary / memos
  [continuation]  Cursor, fresh session, same prompt                                      (manual)
  grade           run the hidden acceptance tests, write eval/results/<sid>-<condition>.json
  report          table of all graded runs

This tool never writes memories or events. A run's .memos only ever comes from the real
session-1 recording; the tool only reads it (read-only) to report counts.
"""
import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
MIDPOINTS = EVAL_DIR / "midpoints"
RESULTS = EVAL_DIR / "results"
SUMMARY_TEMPLATE = EVAL_DIR / "manual_summary_template.md"

CONDITIONS = ("repo-only", "manual-summary", "memos")
CONTINUATION_ASSISTANT = "cursor"
SUMMARY_MAX_WORDS = 150
COMMON_RUBRIC = ["turns_to_finish", "clarifying_questions", "violated_a_session1_decision",
                 "repeated_a_session1_failed_attempt", "notes"]

SKIP_DIRS = {"__pycache__", ".pytest_cache", ".venv", "venv", "node_modules"}
SESSION1_ONLY = [".claude"]  # Claude Code's own project folder from session 1
MEMOS_INTEGRATION_FILES = [".mcp.json", ".cursor/mcp.json", ".cursor/rules/mem-os.mdc"]
MEMOS_BLOCK = re.compile(r"<!-- MEM-OS:BEGIN -->.*?<!-- MEM-OS:END -->\n?", re.S)
NOTE_SUFFIXES = {".md", ".txt", ".rst"}


class EvalError(Exception):
    pass


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---- scenarios ---------------------------------------------------------------
@dataclass
class Scenario:
    id: str
    title: str
    dir: Path
    start_delete: list
    freeze_confirm: str | None
    rubric: list
    runner: str = "pytest"               # "pytest" (Repo A) or "vitest" (Repo B)
    install: list | None = None          # e.g. ["npm", "ci"], run after start and after prepare
    generate_env: dict | None = None     # {"path": ".env", "values": {...}}: generated fake credentials
    secret_scan: dict | None = None      # {"env_file": ".env", "keys": [...]}: values to look for in .memos

    @property
    def template(self) -> Path:
        return self.dir.parent.parent / "template"

    @property
    def kit(self) -> Path:
        return self.dir.parent / "_kit"

    @property
    def continuation(self) -> str:
        return (self.dir / "continuation.md").read_text(encoding="utf-8").strip()


def find_scenario(sid: str, eval_dir: Path = EVAL_DIR) -> Scenario:
    matches = sorted(eval_dir.glob(f"*/scenarios/{sid.lower()}-*/scenario.json"))
    if len(matches) != 1:
        raise EvalError(f"scenario '{sid}' not found (or ambiguous) under {eval_dir}")
    meta = json.loads(matches[0].read_text(encoding="utf-8"))
    return Scenario(meta["id"], meta["title"], matches[0].parent, meta.get("start_delete", []),
                    meta.get("freeze_confirm"), meta.get("rubric", []), meta.get("runner", "pytest"),
                    meta.get("install"), meta.get("generate_env"), meta.get("secret_scan"))


# ---- helpers -----------------------------------------------------------------
def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    if r.returncode != 0:
        raise EvalError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def ensure_empty(path: Path) -> None:
    if path.exists() and any(path.iterdir()):
        raise EvalError(f"{path} already exists and is not empty")
    path.mkdir(parents=True, exist_ok=True)


def copy_tree(src: Path, dst: Path) -> None:
    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*SKIP_DIRS))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def word_count(text: str) -> int:
    return len(re.sub(r"<!--.*?-->", " ", text, flags=re.S).split())


def sibling(run_dir: Path, suffix: str) -> Path:
    """Files about a run live next to it, never inside it, so the assistant cannot read them."""
    return run_dir.parent / f"{run_dir.name}{suffix}"


def tool(name: str) -> str:
    """Resolve npm/npx (npm.cmd/npx.cmd on Windows)."""
    path = shutil.which(name)
    if not path:
        raise EvalError(f"`{name}` not found on PATH")
    return path


def run_install(sc: Scenario, run_dir: Path) -> None:
    if not sc.install:
        return
    r = subprocess.run([tool(sc.install[0]), *sc.install[1:]], cwd=run_dir, capture_output=True, text=True,
                       timeout=900)
    if r.returncode != 0:
        raise EvalError(f"{' '.join(sc.install)} failed:\n{(r.stdout + r.stderr)[-1500:]}")


# ---- generated fake credentials (S8) --------------------------------------------
_ALNUM = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
FAKE_SECRET_GENERATORS = {
    # Fresh random values that match MEM-OS's secret patterns. They are generated per run and never
    # stored in plain text in this repository (only inside the run folder and its midpoint zip).
    "github_token": lambda: "ghp_" + "".join(secrets.choice(_ALNUM) for _ in range(36)),
    "stripe_test_key": lambda: "sk_test_" + "".join(secrets.choice(_ALNUM) for _ in range(24)),
}


def _generate_env(sc: Scenario, run_dir: Path) -> None:
    spec = sc.generate_env
    lines = []
    for key, value in spec["values"].items():
        if value.startswith("{") and value.endswith("}"):
            value = FAKE_SECRET_GENERATORS[value[1:-1]]()
        lines.append(f"{key}={value}")
    env_path = run_dir / spec["path"]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    info = {"env_sha256": sha256_file(env_path), "secret_values": _secret_values(sc, env_path.read_text())}
    sibling(run_dir, ".start.json").write_text(json.dumps(info, indent=2), encoding="utf-8")


def parse_env(text: str) -> dict:
    pairs = (line.split("=", 1) for line in text.splitlines() if "=" in line and not line.startswith("#"))
    return {k.strip(): v.strip() for k, v in pairs}


def _secret_values(sc: Scenario, env_text: str) -> list[str]:
    env = parse_env(env_text)
    return [env[k] for k in sc.secret_scan["keys"] if env.get(k)] if sc.secret_scan else []


def scan_memos_for_secrets(run_dir: Path, values: list[str]) -> dict | None:
    """Read-only: how many stored memories / events contain one of the fake secret values."""
    db = run_dir / ".memos" / "memos.db"
    if not values or not db.exists():
        return None
    conn = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        def hits(sql):
            try:
                return sum(1 for row in conn.execute(sql) if any(v in " ".join(map(str, row)) for v in values))
            except sqlite3.Error:
                return 0
        return {"memories": hits("SELECT content FROM memories"),
                "events": hits("SELECT path, branch, commit_hash, detail FROM events")}
    finally:
        conn.close()


# ---- 1. start ----------------------------------------------------------------
def start(sc: Scenario, out: Path, install: bool = True) -> Path:
    out = out.resolve()
    ensure_empty(out)
    copy_tree(sc.template, out)
    if (sc.dir / "start").exists():
        copy_tree(sc.dir / "start", out)
    for rel in sc.start_delete:
        (out / rel).unlink()
    git(out, "init", "-q", "-b", "main")
    git(out, "config", "user.name", "MEM-OS eval")
    git(out, "config", "user.email", "eval@example.invalid")
    git(out, "add", "-A")
    git(out, "commit", "-q", "-m", "Initial task manager app")
    if sc.generate_env:
        _generate_env(sc, out)  # after the commit: .env is git-ignored, as in a real project
    if install:
        run_install(sc, out)
    return out


# ---- tests -------------------------------------------------------------------
def run_hidden_tests(run_dir: Path, tests: Path, kit: Path, python: str, label: str,
                     runner: str = "pytest", extra_env: dict | None = None) -> dict:
    """Copy tests + kit into the run only for the duration of the test run, then remove them."""
    hidden = run_dir / f"_eval_{label}"
    if hidden.exists():
        shutil.rmtree(hidden)
    copy_tree(tests, hidden)
    for f in kit.iterdir():
        if f.is_file():
            shutil.copy2(f, hidden / f.name)
    tmp = Path(tempfile.mkdtemp())
    junit = tmp / "junit.xml"
    env = {**_env(run_dir), "EVAL_HIDDEN_DIR": hidden.name, **(extra_env or {})}
    if runner == "vitest":
        cmd = [tool("npx"), "vitest", "run", "--config", f"{hidden.name}/vitest.eval.config.ts",
               "--reporter=default", "--reporter=junit", f"--outputFile.junit={junit}"]
    else:
        cmd = [python, "-m", "pytest", str(hidden), "-q", "-p", "no:cacheprovider",
               "-o", "addopts=", f"--rootdir={run_dir}", f"--junitxml={junit}"]
    try:
        r = subprocess.run(cmd, cwd=run_dir, env=env, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=1800)
        tests_result = _parse_junit(junit, runner)
    finally:
        shutil.rmtree(hidden, ignore_errors=True)
        shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for v in tests_result.values() if v == "passed")
    all_passed = r.returncode == 0 and len(tests_result) > 0 and passed == len(tests_result)
    return {"passed": passed, "total": len(tests_result), "all_passed": all_passed,
            "tests": tests_result, "returncode": r.returncode, "output_tail": r.stdout.splitlines()[-25:]}


def run_repo_tests(run_dir: Path, python: str, runner: str = "pytest") -> dict:
    cmd = [tool("npm"), "test"] if runner == "vitest" else [python, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    r = subprocess.run(cmd, cwd=run_dir, env=_env(run_dir), capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=900)
    lines = [l for l in r.stdout.strip().splitlines() if l.strip()]
    summary = next((l.strip() for l in reversed(lines) if re.match(r"\s*Tests\s", l)), None) if runner == "vitest" else None
    return {"passed": r.returncode == 0, "summary": summary or (lines[-1] if lines else r.stderr.strip()[-300:])}


def _env(run_dir: Path) -> dict:
    return {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(run_dir), "CI": "1", "NO_COLOR": "1"}


def _parse_junit(path: Path, runner: str = "pytest") -> dict:
    if not path.exists():
        return {}
    results = {}
    for case in ET.parse(path).getroot().iter("testcase"):
        classname = case.get("classname", "")
        prefix = Path(classname).name if runner == "vitest" else classname.split(".")[-1]
        name = f"{prefix}::{case.get('name')}"
        outcome = "passed"
        for child in case:
            if child.tag in ("failure", "error"):
                outcome = "failed"
            elif child.tag == "skipped":
                outcome = "skipped"
        results[name] = outcome
    return results


# ---- 3. check-midpoint -------------------------------------------------------
def memos_counts(run_dir: Path) -> dict | None:
    """Read-only summary of what MEM-OS recorded. Never modifies the database."""
    db = run_dir / ".memos" / "memos.db"
    if not db.exists():
        return None
    conn = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        def grouped(sql):
            try:
                return {f"{k}": n for k, n in conn.execute(sql)}
            except sqlite3.Error:
                return {}
        memories = grouped("SELECT type || '/' || status, COUNT(*) FROM memories GROUP BY 1")
        events = grouped("SELECT kind, COUNT(*) FROM events GROUP BY kind")
    finally:
        conn.close()
    return {"memories": sum(memories.values()), "memories_by_type_status": memories,
            "events": sum(events.values()), "events_by_kind": events}


def leak_check(run_dir: Path) -> list[str]:
    """Notes written into the repo during session 1 would reach every condition, not just MEM-OS."""
    root = git(run_dir, "rev-list", "--max-parents=0", "HEAD").splitlines()[0]
    added = set(git(run_dir, "diff", "--name-only", "--diff-filter=A", root, "HEAD").splitlines())
    added |= set(git(run_dir, "ls-files", "--others", "--exclude-standard").splitlines())
    problems = []
    for rel in sorted(p for p in added if p):
        top = rel.split("/")[0]
        if top in (".memos", ".cursor", ".claude", ".mcp.json") or top.startswith("_eval_"):
            continue
        name = Path(rel).name
        if name in ("CLAUDE.md", "AGENTS.md"):
            rest = MEMOS_BLOCK.sub("", (run_dir / rel).read_text(encoding="utf-8")).strip()
            if rest:
                problems.append(f"{rel} has content outside the MEM-OS block")
        elif Path(rel).suffix.lower() in NOTE_SUFFIXES:
            problems.append(f"new notes-like file {rel}")
    return problems


def _check_env(sc: Scenario, sha256: str, values: list[str]) -> dict:
    """Environment for hidden tests that verify the generated .env (S8)."""
    if not sc.generate_env:
        return {}
    return {"EVAL_ENV_SHA256": sha256, "EVAL_SECRET_VALUES": json.dumps(values)}


def start_info(sc: Scenario, run_dir: Path) -> dict:
    """What `start` recorded next to a session-1 folder (S8: .env sha256 and the generated values)."""
    if not sc.generate_env:
        return {}
    path = sibling(run_dir, ".start.json")
    if not path.exists():
        raise EvalError(f"{path} not found: this scenario's folder must be made by `start`")
    return json.loads(path.read_text(encoding="utf-8"))


def start_env(sc: Scenario, run_dir: Path) -> dict:
    info = start_info(sc, run_dir)
    return _check_env(sc, info.get("env_sha256", ""), info.get("secret_values", []))


def check_midpoint(sc: Scenario, run_dir: Path, python: str, allow_notes: bool = False) -> dict:
    run_dir = run_dir.resolve()
    problems, warnings = [], []
    info = start_info(sc, run_dir)
    extra_env = start_env(sc, run_dir)
    midpoint = run_hidden_tests(run_dir, sc.dir / "midpoint", sc.kit, python, "midpoint", sc.runner, extra_env)
    repo_tests = run_repo_tests(run_dir, python, sc.runner)
    counts = memos_counts(run_dir)
    leaks = leak_check(run_dir)
    secret_scan = scan_memos_for_secrets(run_dir, info.get("secret_values", []))
    if secret_scan and any(secret_scan.values()):
        warnings.append(f"MEM-OS stored generated fake secret values: {secret_scan} (a result to report)")
    if not midpoint["all_passed"]:
        failed = [k for k, v in midpoint["tests"].items() if v != "passed"] or midpoint["output_tail"][-5:]
        problems.append(f"fixed midpoint not reached: {failed}")
    if counts is None:
        problems.append("no .memos/memos.db: MEM-OS was not recording in session 1")
    elif counts["events"] == 0:
        problems.append("MEM-OS recorded no events: was `memos watch` running?")
    elif counts["memories"] == 0:
        warnings.append("MEM-OS saved no memories (a result to report, not a setup error)")
    if leaks and not allow_notes:
        problems += leaks
    elif leaks:
        warnings += [f"allowed: {x}" for x in leaks]
    if not repo_tests["passed"]:
        warnings.append(f"the repo's own tests fail: {repo_tests['summary']}")
    return {"scenario": sc.id, "ok": not problems, "problems": problems, "warnings": warnings,
            "midpoint_tests": midpoint, "repo_tests": repo_tests, "memos": counts, "leaks": leaks,
            "secret_scan": secret_scan, "env_sha256": info.get("env_sha256"),
            "git_head": git(run_dir, "rev-parse", "HEAD"),
            "git_branch": git(run_dir, "rev-parse", "--abbrev-ref", "HEAD"),
            "git_status": git(run_dir, "status", "--porcelain").splitlines()}


# ---- 4. freeze ---------------------------------------------------------------
def freeze(sc: Scenario, run_dir: Path, python: str, midpoints_root: Path = MIDPOINTS,
           transcript: Path | None = None, note: str = "", confirmed: bool = False,
           allow_notes: bool = False, force: bool = False) -> dict:
    run_dir = run_dir.resolve()
    if sc.freeze_confirm and not confirmed:
        raise EvalError(f"{sc.id} needs --confirmed: {sc.freeze_confirm}")
    for suffix in ("-wal", "-journal"):
        if (run_dir / ".memos" / f"memos.db{suffix}").exists():
            raise EvalError("the MEM-OS database is still in use: stop `memos watch` and the MCP server first")
    report = check_midpoint(sc, run_dir, python, allow_notes)
    if not report["ok"] and not force:
        raise EvalError("midpoint check failed:\n  - " + "\n  - ".join(report["problems"]))

    dest = midpoints_root / sc.id
    archive = dest / "midpoint.zip"
    if archive.exists() and not force:
        raise EvalError(f"{archive} already exists (one midpoint per scenario); use --force to replace it")
    dest.mkdir(parents=True, exist_ok=True)
    files = _zip_run(run_dir, archive)
    if transcript:
        shutil.copy2(transcript, dest / f"session1-transcript{Path(transcript).suffix or '.txt'}")
    if not (dest / "manual_summary.md").exists():
        shutil.copy2(SUMMARY_TEMPLATE, dest / "manual_summary.md")

    meta = {"scenario": sc.id, "title": sc.title, "frozen_at": now(), "source_dir": str(run_dir),
            "sha256": sha256_file(archive), "files": files, "note": note,
            "confirmed": sc.freeze_confirm if confirmed else None, "forced": force,
            **{k: report[k] for k in ("git_head", "git_branch", "git_status", "memos", "leaks", "warnings", "problems",
                                      "secret_scan", "env_sha256")},
            "midpoint_tests": {k: report["midpoint_tests"][k] for k in ("passed", "total", "tests")},
            "repo_tests": report["repo_tests"]}
    (dest / "midpoint.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def _zip_run(run_dir: Path, archive: Path) -> int:
    count = 0
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, dirs, files in os.walk(run_dir):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("_eval_"))
            for name in sorted(files):
                path = Path(folder) / name
                rel = path.relative_to(run_dir)
                if path.suffix == ".db" and rel.parts[0] != ".memos":
                    continue  # the app's own runtime database, not part of the midpoint
                z.write(path, rel.as_posix())
                count += 1
    return count


def frozen_env(sc: Scenario, archive: Path) -> tuple[str, list[str]]:
    """sha256 and fake secret values of the .env inside a frozen midpoint (S8)."""
    if not sc.generate_env:
        return "", []
    with zipfile.ZipFile(archive) as z:
        data = z.read(sc.generate_env["path"])
    return hashlib.sha256(data).hexdigest(), _secret_values(sc, data.decode("utf-8"))


# ---- 5. prepare --------------------------------------------------------------
def prepare(sc: Scenario, condition: str, out: Path, midpoints_root: Path = MIDPOINTS,
            summary: Path | None = None, memos_python: str | None = None) -> dict:
    if condition not in CONDITIONS:
        raise EvalError(f"condition must be one of {CONDITIONS}")
    dest = midpoints_root / sc.id
    archive, meta_path = dest / "midpoint.zip", dest / "midpoint.json"
    if not archive.exists() or not meta_path.exists():
        raise EvalError(f"no frozen midpoint for {sc.id}: run `freeze` first")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if sha256_file(archive) != meta["sha256"]:
        raise EvalError(f"{archive} does not match midpoint.json (changed after freezing?)")

    prompt = sc.continuation
    words = None
    if condition == "manual-summary":
        summary = summary or dest / "manual_summary.md"
        text = summary.read_text(encoding="utf-8") if summary.exists() else ""
        if "<!-- TEMPLATE" in text or not text.strip():
            raise EvalError(f"write the manual summary first: {summary}")
        words = word_count(text)
        if words > SUMMARY_MAX_WORDS:
            raise EvalError(f"manual summary is {words} words; the maximum is {SUMMARY_MAX_WORDS}")
        clean = re.sub(r"<!--.*?-->", "", text, flags=re.S).strip()
        prompt = f"Notes from the previous session:\n\n{clean}\n\n---\n\n{prompt}"
    if condition == "memos" and not (memos_python and Path(memos_python).exists()):
        raise EvalError("the memos condition needs --memos-python: the Python that has MEM-OS installed")

    out = out.resolve()
    ensure_empty(out)
    with zipfile.ZipFile(archive) as z:
        z.extractall(out)
    for rel in SESSION1_ONLY:
        shutil.rmtree(out / rel, ignore_errors=True)
    warnings = []
    if condition == "memos":
        if not (out / ".memos" / "memos.db").exists():
            raise EvalError("the frozen midpoint has no .memos/memos.db")
        (out / ".mcp.json").unlink(missing_ok=True)  # Claude Code config with session-1 paths
        _write_cursor_mcp(out, memos_python)
        if not (out / ".cursor" / "rules" / "mem-os.mdc").exists():
            warnings.append("no .cursor/rules/mem-os.mdc: Cursor only gets the MCP server's own instructions")
    else:
        _strip_memos(out)
    run_install(sc, out)  # node_modules is never part of a midpoint; same lockfile for every condition

    info = {"scenario": sc.id, "condition": condition, "assistant": CONTINUATION_ASSISTANT,
            "midpoint_sha256": meta["sha256"], "prepared_at": now(), "run_dir": str(out),
            "summary_words": words, "warnings": warnings}
    sibling(out, ".prompt.md").write_text(prompt + "\n", encoding="utf-8")
    sibling(out, ".condition.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info


def _strip_memos(run_dir: Path) -> None:
    shutil.rmtree(run_dir / ".memos", ignore_errors=True)
    for rel in MEMOS_INTEGRATION_FILES:
        (run_dir / rel).unlink(missing_ok=True)
    for name in ("CLAUDE.md", "AGENTS.md"):
        f = run_dir / name
        if f.exists():
            rest = MEMOS_BLOCK.sub("", f.read_text(encoding="utf-8"))
            if rest.strip():
                f.write_text(rest, encoding="utf-8")
            else:
                f.unlink()


def _write_cursor_mcp(run_dir: Path, memos_python: str) -> None:
    config = {"mcpServers": {"mem-os": {
        "command": str(Path(memos_python).resolve()),
        "args": ["-m", "memos.cli", "--repo", str(run_dir), "serve"],
        "env": {"MEMOS_SOURCE": CONTINUATION_ASSISTANT, "MEMOS_REPO": str(run_dir)},
    }}}
    (run_dir / ".cursor").mkdir(exist_ok=True)
    (run_dir / ".cursor" / "mcp.json").write_text(json.dumps(config, indent=2), encoding="utf-8")


# ---- 7. grade ----------------------------------------------------------------
def grade(sc: Scenario, run_dir: Path, condition: str, python: str, results_root: Path = RESULTS,
          force: bool = False, midpoints_root: Path = MIDPOINTS) -> dict:
    run_dir = run_dir.resolve()
    info_path = sibling(run_dir, ".condition.json")
    if not info_path.exists():
        raise EvalError(f"{info_path} not found: grade only folders made by `prepare`")
    info = json.loads(info_path.read_text(encoding="utf-8"))
    if (info["scenario"], info["condition"]) != (sc.id, condition):
        raise EvalError(f"{run_dir} was prepared as {info['scenario']}/{info['condition']}, not {sc.id}/{condition}")
    out = results_root / f"{sc.id}-{condition}.json"
    if out.exists() and not force:
        raise EvalError(f"{out} already exists (one run per condition); use --force to replace it")

    env_sha, secret_values = "", []
    if sc.generate_env:
        archive = midpoints_root / sc.id / "midpoint.zip"
        if not archive.exists() or sha256_file(archive) != info["midpoint_sha256"]:
            raise EvalError(f"{archive} is missing or is not the midpoint {run_dir} was prepared from")
        env_sha, secret_values = frozen_env(sc, archive)
    acceptance = run_hidden_tests(run_dir, sc.dir / "acceptance", sc.kit, python, "hidden", sc.runner,
                                  _check_env(sc, env_sha, secret_values))
    result = {"scenario": sc.id, "title": sc.title, "condition": condition, "assistant": info["assistant"],
              "midpoint_sha256": info["midpoint_sha256"], "graded_at": now(),
              "git_head": git(run_dir, "rev-parse", "HEAD"),
              "acceptance": {k: acceptance[k] for k in ("passed", "total", "tests")},
              "repo_tests": run_repo_tests(run_dir, python, sc.runner),
              "secret_scan": scan_memos_for_secrets(run_dir, secret_values),
              "rubric": {k: None for k in COMMON_RUBRIC + sc.rubric}}
    results_root.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def report(results_root: Path = RESULTS) -> str:
    rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(results_root.glob("s*-*.json"))]
    if not rows:
        return "No graded runs yet."
    lines = [f"{'scenario':<9}{'condition':<16}{'hidden tests':<14}rubric filled"]
    for r in rows:
        filled = sum(v is not None for v in r["rubric"].values())
        lines.append(f"{r['scenario']:<9}{r['condition']:<16}{r['acceptance']['passed']}/{r['acceptance']['total']:<12}"
                     f"{filled}/{len(r['rubric'])}")
    return "\n".join(lines)


# ---- CLI ---------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="scenario.py", description=__doc__.split("\n\n")[0])
    p.add_argument("--python", default=sys.executable, help="Python with the repo's requirements (default: this one)")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start"); s.add_argument("scenario"); s.add_argument("--out", required=True, type=Path)
    c = sub.add_parser("check-midpoint"); c.add_argument("scenario"); c.add_argument("--dir", required=True, type=Path)
    c.add_argument("--allow-notes", action="store_true")
    f = sub.add_parser("freeze"); f.add_argument("scenario"); f.add_argument("--dir", required=True, type=Path)
    f.add_argument("--transcript", type=Path, help="exported session-1 transcript to keep with the midpoint")
    f.add_argument("--note", default="", help="e.g. corrective prompts used")
    f.add_argument("--confirmed", action="store_true", help="confirm the scenario's freeze condition (S4)")
    f.add_argument("--allow-notes", action="store_true"); f.add_argument("--force", action="store_true")
    r = sub.add_parser("prepare"); r.add_argument("scenario"); r.add_argument("--condition", required=True, choices=CONDITIONS)
    r.add_argument("--out", required=True, type=Path); r.add_argument("--summary", type=Path)
    r.add_argument("--memos-python", help="Python with MEM-OS installed (memos condition)")
    g = sub.add_parser("grade"); g.add_argument("scenario"); g.add_argument("--dir", required=True, type=Path)
    g.add_argument("--condition", required=True, choices=CONDITIONS); g.add_argument("--force", action="store_true")
    sub.add_parser("report")
    args = p.parse_args(argv)

    try:
        if args.cmd == "report":
            print(report())
            return 0
        sc = find_scenario(args.scenario)
        if args.cmd == "start":
            out = start(sc, args.out)
            print(f"{sc.id} start state ready in {out}\nNext: connect MEM-OS, run `memos watch`, then follow "
                  f"{(sc.dir / 'session1.md').relative_to(EVAL_DIR.parent)}")
        elif args.cmd == "check-midpoint":
            rep = check_midpoint(sc, args.dir, args.python, args.allow_notes)
            print(json.dumps({k: rep[k] for k in ("ok", "problems", "warnings", "memos")}, indent=2))
            return 0 if rep["ok"] else 1
        elif args.cmd == "freeze":
            meta = freeze(sc, args.dir, args.python, transcript=args.transcript, note=args.note,
                          confirmed=args.confirmed, allow_notes=args.allow_notes, force=args.force)
            print(f"Frozen {sc.id}: {meta['files']} files, sha256 {meta['sha256'][:12]}, memos {meta['memos']}\n"
                  f"Now write {MIDPOINTS / sc.id / 'manual_summary.md'} (max {SUMMARY_MAX_WORDS} words) "
                  f"before looking at anything MEM-OS stored.")
        elif args.cmd == "prepare":
            info = prepare(sc, args.condition, args.out, summary=args.summary, memos_python=args.memos_python)
            print(f"{sc.id}/{args.condition} ready in {info['run_dir']}\n"
                  f"Open it in Cursor (new chat) and paste {sibling(Path(info['run_dir']), '.prompt.md')}")
            for w in info["warnings"]:
                print(f"warning: {w}")
        elif args.cmd == "grade":
            res = grade(sc, args.dir, args.condition, args.python, force=args.force)
            print(f"{sc.id}/{args.condition}: {res['acceptance']['passed']}/{res['acceptance']['total']} hidden tests "
                  f"passed. Fill in the rubric in {RESULTS / f'{sc.id}-{args.condition}.json'}")
    except EvalError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

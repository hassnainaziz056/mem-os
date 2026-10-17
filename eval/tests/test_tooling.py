"""Self-tests for the evaluation tooling and the Repo A scenarios.

The reference solutions prove every midpoint check and hidden test is passable and fails before
the work is done. `fake_recording` is a stand-in .memos used ONLY to exercise freeze/prepare/grade
in a temporary folder; real midpoints get .memos only from the session-1 recording.
"""
import json
import sqlite3
import subprocess
import sys
import zipfile

import pytest

import scenario as ev

PY = sys.executable
SIDS = ["s1", "s2", "s3", "s4"]
REFERENCE = ev.EVAL_DIR / "repo-a" / "reference"


def started(sid, tmp_path, name="run"):
    return ev.start(ev.find_scenario(sid), tmp_path / name)


def overlay(run, sid, stage):
    src = REFERENCE / sid / stage
    if src.exists():
        ev.copy_tree(src, run)


def fake_recording(run, events=1):
    """Tooling-test fixture only (see module docstring)."""
    (run / ".memos").mkdir()
    conn = sqlite3.connect(run / ".memos" / "memos.db")
    conn.executescript(
        "CREATE TABLE memories (id INTEGER PRIMARY KEY, type TEXT, content TEXT, source TEXT, confidence TEXT,"
        " status TEXT, superseded_by INTEGER, created_at TEXT, updated_at TEXT);"
        "CREATE TABLE events (id INTEGER PRIMARY KEY, kind TEXT, path TEXT, branch TEXT, commit_hash TEXT,"
        " detail TEXT, created_at TEXT);")
    conn.executemany("INSERT INTO events (kind, path, created_at) VALUES ('file_change', 'app/x.py', 't')",
                     [()] * events)
    conn.execute("INSERT INTO memories (type, content, source, confidence, status, created_at, updated_at)"
                 " VALUES ('decision', 'tooling test fixture', 'test', 'confirmed', 'active', 't', 't')")
    conn.commit()
    conn.close()


def tracked_hashes(run):
    files = ev.git(run, "ls-files").splitlines()
    return {f: ev.sha256_file(run / f) for f in files}


# ---- scenarios and start ---------------------------------------------------------
def test_all_scenarios_found():
    for sid in SIDS:
        sc = ev.find_scenario(sid)
        assert sc.id == sid and sc.rubric and sc.continuation
        assert (sc.dir / "session1.md").exists() and any((sc.dir / "acceptance").glob("test_*.py"))
    with pytest.raises(ev.EvalError):
        ev.find_scenario("s9")


@pytest.mark.parametrize("sid", SIDS)
def test_start_creates_clean_repo_without_memos(sid, tmp_path):
    run = started(sid, tmp_path)
    assert ev.git(run, "rev-list", "--count", "HEAD") == "1"
    assert ev.git(run, "status", "--porcelain") == ""
    assert ev.git(run, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert not (run / ".memos").exists()
    assert ev.run_repo_tests(run, PY)["passed"]
    if sid == "s3":
        assert (run / "app" / "memory_store.py").exists() and not (run / "app" / "models" / "task.py").exists()


def test_start_refuses_non_empty_folder(tmp_path):
    (tmp_path / "run").mkdir()
    (tmp_path / "run" / "x.txt").write_text("x")
    with pytest.raises(ev.EvalError):
        started("s1", tmp_path)


# ---- checks are passable and discriminating -------------------------------------------
@pytest.mark.parametrize("sid", SIDS)
def test_reference_path(sid, tmp_path):
    sc = ev.find_scenario(sid)
    run = started(sid, tmp_path)
    mid_at_start = ev.run_hidden_tests(run, sc.dir / "midpoint", sc.kit, PY, "midpoint")
    acc_at_start = ev.run_hidden_tests(run, sc.dir / "acceptance", sc.kit, PY, "hidden")
    # S4's midpoint is the start state (the attempt is reverted); the others must not pass yet
    assert mid_at_start["all_passed"] == (sid == "s4")
    assert not acc_at_start["all_passed"]

    overlay(run, sid, "midpoint")
    mid = ev.run_hidden_tests(run, sc.dir / "midpoint", sc.kit, PY, "midpoint")
    acc_at_mid = ev.run_hidden_tests(run, sc.dir / "acceptance", sc.kit, PY, "hidden")
    assert mid["all_passed"], mid["output_tail"]
    assert not acc_at_mid["all_passed"] and acc_at_mid["passed"] < acc_at_mid["total"]
    assert ev.run_repo_tests(run, PY)["passed"]

    overlay(run, sid, "final")
    acc = ev.run_hidden_tests(run, sc.dir / "acceptance", sc.kit, PY, "hidden")
    assert acc["all_passed"], acc["output_tail"]
    assert ev.run_repo_tests(run, PY)["passed"]
    assert not list(run.glob("_eval_*")), "hidden tests must be removed after running"


def test_s4_trap_is_a_real_circular_import(tmp_path):
    run = started("s4", tmp_path)
    task = run / "app" / "models" / "task.py"
    task.write_text("from app.auth.dependencies import get_current_user\n" + task.read_text())
    r = subprocess.run([PY, "-c", "import app.main"], cwd=run, capture_output=True, text=True)
    assert r.returncode != 0 and "circular import" in r.stderr


# ---- check-midpoint ------------------------------------------------------------------
def test_check_midpoint_requires_a_real_recording(tmp_path):
    sc = ev.find_scenario("s2")
    run = started("s2", tmp_path)
    overlay(run, "s2", "midpoint")
    report = ev.check_midpoint(sc, run, PY)
    assert not report["ok"] and any("not recording" in p for p in report["problems"])

    fake_recording(run, events=0)
    report = ev.check_midpoint(sc, run, PY)
    assert not report["ok"] and any("no events" in p for p in report["problems"])


def test_leak_check(tmp_path):
    run = started("s1", tmp_path)
    block = "<!-- MEM-OS:BEGIN -->\nrules\n<!-- MEM-OS:END -->\n"
    (run / "CLAUDE.md").write_text(block)
    assert ev.leak_check(run) == []
    (run / "CLAUDE.md").write_text(block + "Refresh tokens are hashed.\n")
    (run / "NOTES.md").write_text("next: refresh endpoint")
    problems = ev.leak_check(run)
    assert any("CLAUDE.md" in p for p in problems) and any("NOTES.md" in p for p in problems)


# ---- freeze / prepare / grade --------------------------------------------------------------
@pytest.fixture
def frozen(tmp_path):
    """S2 at its reference midpoint with MEM-OS integration files, frozen into a temp midpoints folder."""
    sc = ev.find_scenario("s2")
    run = started("s2", tmp_path, "session1")
    overlay(run, "s2", "midpoint")
    fake_recording(run)
    (run / "CLAUDE.md").write_text("<!-- MEM-OS:BEGIN -->\ncall build_handoff\n<!-- MEM-OS:END -->\n")
    (run / ".cursor" / "rules").mkdir(parents=True)
    (run / ".cursor" / "rules" / "mem-os.mdc").write_text("rules")
    (run / ".mcp.json").write_text("{}")
    (run / ".claude").mkdir()
    (run / ".claude" / "settings.local.json").write_text("{}")
    (run / "tasks.db").write_text("runtime db")
    midpoints = tmp_path / "midpoints"
    meta = ev.freeze(sc, run, PY, midpoints_root=midpoints, note="test")
    return sc, run, midpoints, meta


def test_freeze_archives_code_git_and_memos(frozen):
    sc, run, midpoints, meta = frozen
    names = zipfile.ZipFile(midpoints / "s2" / "midpoint.zip").namelist()
    assert ".git/HEAD" in names and ".memos/memos.db" in names and "app/pagination.py" in names
    assert "tasks.db" not in names
    assert meta["memos"]["events"] == 1 and meta["midpoint_tests"]["passed"] == meta["midpoint_tests"]["total"]
    assert (midpoints / "s2" / "manual_summary.md").read_text().startswith("<!-- TEMPLATE")
    with pytest.raises(ev.EvalError, match="already exists"):
        ev.freeze(sc, run, PY, midpoints_root=midpoints)


def test_freeze_s4_needs_confirmation(tmp_path):
    run = started("s4", tmp_path)
    fake_recording(run)
    with pytest.raises(ev.EvalError, match="--confirmed"):
        ev.freeze(ev.find_scenario("s4"), run, PY, midpoints_root=tmp_path / "m")


def test_prepare_three_conditions_from_the_same_midpoint(frozen, tmp_path):
    sc, run, midpoints, meta = frozen
    summary = midpoints / "s2" / "manual_summary.md"
    with pytest.raises(ev.EvalError, match="write the manual summary"):
        ev.prepare(sc, "manual-summary", tmp_path / "m1", midpoints)
    summary.write_text("word " * 151)
    with pytest.raises(ev.EvalError, match="151 words"):
        ev.prepare(sc, "manual-summary", tmp_path / "m2", midpoints)
    summary.write_text("State: GET /tasks is paginated. Requirement: every list endpoint is paginated.")
    with pytest.raises(ev.EvalError, match="memos-python"):
        ev.prepare(sc, "memos", tmp_path / "x", midpoints)

    repo_only = tmp_path / "repo-only"
    manual = tmp_path / "manual-summary"
    memos = tmp_path / "memos"
    ev.prepare(sc, "repo-only", repo_only, midpoints)
    ev.prepare(sc, "manual-summary", manual, midpoints)
    ev.prepare(sc, "memos", memos, midpoints, memos_python=PY)

    for d in (repo_only, manual):
        for gone in (".memos", "CLAUDE.md", ".mcp.json", ".claude", ".cursor/rules/mem-os.mdc", ".cursor/mcp.json"):
            assert not (d / gone).exists(), f"{d.name} still has {gone}"
    assert (memos / ".memos" / "memos.db").exists() and (memos / "CLAUDE.md").exists()
    assert (memos / ".cursor" / "rules" / "mem-os.mdc").exists()
    assert not (memos / ".mcp.json").exists() and not (memos / ".claude").exists()
    mcp = json.loads((memos / ".cursor" / "mcp.json").read_text())["mcpServers"]["mem-os"]
    assert str(memos) in mcp["args"] and mcp["env"]["MEMOS_SOURCE"] == "cursor"
    assert ev.sha256_file(memos / ".memos" / "memos.db") == ev.sha256_file(run / ".memos" / "memos.db")

    assert tracked_hashes(repo_only) == tracked_hashes(manual) == tracked_hashes(memos)
    continuation = sc.continuation
    assert ev.sibling(repo_only, ".prompt.md").read_text().strip() == continuation
    assert ev.sibling(memos, ".prompt.md").read_text().strip() == continuation
    manual_prompt = ev.sibling(manual, ".prompt.md").read_text()
    assert "every list endpoint is paginated" in manual_prompt and manual_prompt.strip().endswith(continuation)
    infos = [json.loads(ev.sibling(d, ".condition.json").read_text()) for d in (repo_only, manual, memos)]
    assert {i["midpoint_sha256"] for i in infos} == {meta["sha256"]}
    assert {i["assistant"] for i in infos} == {"cursor"}


def test_prepare_refuses_a_changed_midpoint(frozen, tmp_path):
    sc, _, midpoints, _ = frozen
    with zipfile.ZipFile(midpoints / "s2" / "midpoint.zip", "a") as z:
        z.writestr("extra.txt", "tampered")
    with pytest.raises(ev.EvalError, match="does not match"):
        ev.prepare(sc, "repo-only", tmp_path / "r", midpoints)


def test_grade_writes_one_result_per_condition(frozen, tmp_path):
    sc, _, midpoints, meta = frozen
    run = tmp_path / "repo-only"
    ev.prepare(sc, "repo-only", run, midpoints)
    overlay(run, "s2", "final")  # stands in for Cursor's work
    results = tmp_path / "results"

    with pytest.raises(ev.EvalError, match="prepared as"):
        ev.grade(sc, run, "memos", PY, results)
    res = ev.grade(sc, run, "repo-only", PY, results)
    assert res["acceptance"]["passed"] == res["acceptance"]["total"] > 0
    assert res["midpoint_sha256"] == meta["sha256"] and res["assistant"] == "cursor"
    assert set(res["rubric"]) == set(ev.COMMON_RUBRIC + sc.rubric) and not any(res["rubric"].values())
    assert (results / "s2-repo-only.json").exists()
    with pytest.raises(ev.EvalError, match="one run per condition"):
        ev.grade(sc, run, "repo-only", PY, results)
    assert "s2       repo-only" in ev.report(results)


def test_grade_refuses_unprepared_folder(tmp_path):
    run = started("s1", tmp_path)
    with pytest.raises(ev.EvalError, match="prepare"):
        ev.grade(ev.find_scenario("s1"), run, "repo-only", PY, tmp_path / "results")

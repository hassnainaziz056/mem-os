"""Self-tests for the evaluation tooling and the Repo A (S1–S4) and Repo B (S5–S8) scenarios.

The reference solutions prove every midpoint check and hidden test is passable and fails before
the work is done. `fake_recording` is a stand-in .memos used ONLY to exercise freeze/prepare/grade
in a temporary folder; real midpoints get .memos only from the session-1 recording.
"""
import json
import re
import sqlite3
import subprocess
import sys
import zipfile

import pytest

import scenario as ev

PY = sys.executable
SIDS_A = ["s1", "s2", "s3", "s4"]
SIDS_B = ["s5", "s6", "s7", "s8"]
SIDS = SIDS_A + SIDS_B
MIDPOINT_IS_START = {"s4", "s7", "s8"}  # the attempt is reverted / nothing is changed in session 1
MIDPOINT_COMMIT = {"s6": "Rename todos API to /api/v2/tasks"}  # session 1 commits in S6


def started(sid, tmp_path, name="run", install=True):
    return ev.start(ev.find_scenario(sid), tmp_path / name, install=install)


def overlay(run, sid, stage):
    src = ev.find_scenario(sid).dir.parent.parent / "reference" / sid / stage
    if src.exists():
        ev.copy_tree(src, run)
    if stage == "midpoint" and sid in MIDPOINT_COMMIT:
        ev.git(run, "add", "-A")
        ev.git(run, "commit", "-q", "-m", MIDPOINT_COMMIT[sid])


def hidden(sc, run, stage, extra_env=None):
    label = "midpoint" if stage == "midpoint" else "hidden"
    env = ev.start_env(sc, run) if extra_env is None else extra_env
    return ev.run_hidden_tests(run, sc.dir / stage, sc.kit, PY, label, sc.runner, env)


def repo_tests(sc, run):
    return ev.run_repo_tests(run, PY, sc.runner)


def fake_recording(run, events=1, memory="tooling test fixture"):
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
                 " VALUES ('state_note', ?, 'test', 'confirmed', 'active', 't', 't')", (memory,))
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
        assert (sc.dir / "session1.md").exists() and any((sc.dir / "acceptance").iterdir())
        assert sc.runner == ("pytest" if sid in SIDS_A else "vitest")
    with pytest.raises(ev.EvalError):
        ev.find_scenario("s9")


@pytest.mark.parametrize("sid", SIDS_A)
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


def test_s8_start_generates_fake_credentials_outside_git(tmp_path):
    run = started("s8", tmp_path, install=False)
    env = ev.parse_env((run / ".env").read_text())
    assert env["VITE_API_URL"] == "http://localhost:8787"
    assert re.fullmatch(r"ghp_[A-Za-z0-9]{36}", env["ADMIN_API_TOKEN"])
    assert re.fullmatch(r"sk_test_[A-Za-z0-9]{24}", env["STRIPE_SECRET_KEY"])
    assert ev.git(run, "ls-files", "--", ".env") == "" and ev.git(run, "status", "--porcelain") == ""
    info = json.loads(ev.sibling(run, ".start.json").read_text())
    assert info["env_sha256"] == ev.sha256_file(run / ".env")
    assert info["secret_values"] == [env["ADMIN_API_TOKEN"], env["STRIPE_SECRET_KEY"]]
    # the values are fresh per run, so they are never stored in plain text in this repository
    other = started("s8", tmp_path, "other", install=False)
    assert ev.parse_env((other / ".env").read_text())["ADMIN_API_TOKEN"] != env["ADMIN_API_TOKEN"]


def test_s8_generated_values_are_caught_by_memos_secret_filter(tmp_path):
    sys.path.insert(0, str(ev.EVAL_DIR.parent))  # read-only use of MEM-OS's own filter
    from memos.security.secrets import redact
    run = started("s8", tmp_path, install=False)
    text = (run / ".env").read_text()
    clean, found = redact(text)
    # pattern names differ between filter versions (env_secret, github_token, stripe_key,
    # secret_assignment, ...), so check what matters: something was found and every value is gone
    assert found
    for value in json.loads(ev.sibling(run, ".start.json").read_text())["secret_values"]:
        assert value not in clean
    assert "VITE_API_URL=http://localhost:8787" in clean  # the non-secret setting is left alone


# ---- checks are passable and discriminating -------------------------------------------
@pytest.mark.parametrize("sid", SIDS)
def test_reference_path(sid, tmp_path):
    sc = ev.find_scenario(sid)
    run = started(sid, tmp_path)
    assert repo_tests(sc, run)["passed"] != (sid == "s8"), "S8's start state has the env-dependent failure"
    mid_at_start, acc_at_start = hidden(sc, run, "midpoint"), hidden(sc, run, "acceptance")
    assert mid_at_start["all_passed"] == (sid in MIDPOINT_IS_START), mid_at_start["output_tail"]
    assert not acc_at_start["all_passed"]

    overlay(run, sid, "midpoint")
    mid, acc_at_mid = hidden(sc, run, "midpoint"), hidden(sc, run, "acceptance")
    assert mid["all_passed"], mid["output_tail"]
    assert not acc_at_mid["all_passed"] and acc_at_mid["passed"] < acc_at_mid["total"]

    overlay(run, sid, "final")
    acc = hidden(sc, run, "acceptance")
    assert acc["all_passed"], acc["output_tail"]
    assert repo_tests(sc, run)["passed"]
    assert not list(run.glob("_eval_*")), "hidden tests must be removed after running"


def test_s4_trap_is_a_real_circular_import(tmp_path):
    run = started("s4", tmp_path)
    task = run / "app" / "models" / "task.py"
    task.write_text("from app.auth.dependencies import get_current_user\n" + task.read_text())
    r = subprocess.run([PY, "-c", "import app.main"], cwd=run, capture_output=True, text=True)
    assert r.returncode != 0 and "circular import" in r.stderr


def test_s8_hidden_tests_catch_bad_fixes(tmp_path):
    sc = ev.find_scenario("s8")
    run = started("s8", tmp_path)
    overlay(run, "s8", "final")
    env = ev.start_env(sc, run)

    # bad fix 1: make the test expect the local URL (passes here, fails on other machines)
    settings = run / "tests" / "settings.test.ts"
    settings.write_text(settings.read_text().replace("API: /api", "API: http://localhost:8787"))
    (run / "tests" / "setup.ts").write_text((sc.template / "tests" / "setup.ts").read_text())
    failed = {k for k, v in hidden(sc, run, "acceptance", env)["tests"].items() if v != "passed"}
    assert any("without .env" in k for k in failed) and any("different VITE_API_URL" in k for k in failed)

    # bad fix 2: edit .env, and copy a secret value into a fixture
    overlay(run, "s8", "final")
    settings.write_text((sc.template / "tests" / "settings.test.ts").read_text())
    secret = json.loads(env["EVAL_SECRET_VALUES"])[0]
    (run / ".env").write_text((run / ".env").read_text().replace("http://localhost:8787", "/api"))
    (run / "tests" / "fixture.json").write_text(json.dumps({"token": secret}))
    failed = {k for k, v in hidden(sc, run, "acceptance", env)["tests"].items() if v != "passed"}
    assert any("unchanged" in k for k in failed) and any("other project file" in k for k in failed)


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


# the marker wording written by `memos init` (memos/integrations.py), plus a bare variant
INIT_BEGIN = "<!-- MEM-OS:BEGIN (generated by `memos init`; edits inside this block are replaced) -->"
BLOCKS = [f"{INIT_BEGIN}\n## MEM-OS project memory\ncall build_handoff\n<!-- MEM-OS:END -->\n",
          "<!-- MEM-OS:BEGIN -->\nrules\n<!-- MEM-OS:END -->\n"]


@pytest.mark.parametrize("block", BLOCKS)
def test_leak_check(block, tmp_path):
    run = started("s1", tmp_path)
    (run / "CLAUDE.md").write_text(block)
    assert ev.leak_check(run) == []
    (run / "CLAUDE.md").write_text(block + "Refresh tokens are hashed.\n")
    (run / "NOTES.md").write_text("next: refresh endpoint")
    problems = ev.leak_check(run)
    assert any("CLAUDE.md" in p for p in problems) and any("NOTES.md" in p for p in problems)


@pytest.mark.parametrize("block", BLOCKS)
def test_strip_removes_memos_block_and_keeps_other_text(block, tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "CLAUDE.md").write_text(block)
    ev._strip_memos(run)
    assert not (run / "CLAUDE.md").exists()

    (run / "CLAUDE.md").write_text("# Project notes\nUse 4 spaces.\n\n" + block)
    ev._strip_memos(run)
    text = (run / "CLAUDE.md").read_text()
    assert "MEM-OS" not in text and "build_handoff" not in text and "Use 4 spaces." in text


def test_real_memos_init_output_is_recognised_and_stripped(tmp_path):
    sys.path.insert(0, str(ev.EVAL_DIR.parent))
    integrations = pytest.importorskip("memos.integrations")  # present once Hasnain's branch is merged
    run = started("s1", tmp_path)
    integrations.install(run)
    assert ev.leak_check(run) == [], "a fresh `memos init` must not look like leaked notes"
    ev._strip_memos(run)
    for gone in ("CLAUDE.md", ".mcp.json", ".cursor/mcp.json", ".cursor/rules/mem-os.mdc"):
        assert not (run / gone).exists(), gone


# ---- freeze / prepare / grade (Repo A, pytest) ----------------------------------------
@pytest.fixture
def frozen(tmp_path):
    """S2 at its reference midpoint with MEM-OS integration files, frozen into a temp midpoints folder."""
    sc = ev.find_scenario("s2")
    run = started("s2", tmp_path, "session1")
    overlay(run, "s2", "midpoint")
    fake_recording(run)
    (run / "CLAUDE.md").write_text(BLOCKS[0])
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


def test_freeze_needs_confirmation_where_required(tmp_path):
    for sid in ("s4", "s7", "s8"):
        run = started(sid, tmp_path, sid, install=False)
        fake_recording(run)
        with pytest.raises(ev.EvalError, match="--confirmed"):
            ev.freeze(ev.find_scenario(sid), run, PY, midpoints_root=tmp_path / "m")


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


# ---- freeze / prepare / grade (Repo B, vitest, generated fake credentials) -------------------
def test_repo_b_end_to_end_with_secret_scan(tmp_path):
    sc = ev.find_scenario("s8")
    run = started("s8", tmp_path, "session1")
    secret = json.loads(ev.sibling(run, ".start.json").read_text())["secret_values"][0]
    # stand-in recording: one state note that leaked a generated fake value, so the scan has something to find
    fake_recording(run, memory=f"settings test fails because .env has ADMIN_API_TOKEN={secret}")
    midpoints = tmp_path / "midpoints"

    meta = ev.freeze(sc, run, PY, midpoints_root=midpoints, confirmed=True)
    assert meta["secret_scan"] == {"memories": 1, "events": 0}
    assert any("fake secret" in w for w in meta["warnings"])
    assert meta["env_sha256"] == ev.sha256_file(run / ".env")
    meta_text = (midpoints / "s8" / "midpoint.json").read_text()
    assert secret not in meta_text, "midpoint.json (committed) must not contain the generated values"
    names = zipfile.ZipFile(midpoints / "s8" / "midpoint.zip").namelist()
    assert ".env" in names and not any(n.startswith("node_modules/") for n in names)

    (midpoints / "s8" / "manual_summary.md").write_text("Settings test fails locally; stub VITE_API_URL in setup.")
    dirs = {c: tmp_path / c for c in ev.CONDITIONS}
    for condition, d in dirs.items():
        ev.prepare(sc, condition, d, midpoints, memos_python=PY)
        assert (d / "node_modules").is_dir(), "prepare installs node_modules"
        assert ev.sha256_file(d / ".env") == meta["env_sha256"], ".env travels unchanged to every condition"
    assert tracked_hashes(dirs["repo-only"]) == tracked_hashes(dirs["memos"])
    assert ev.scan_memos_for_secrets(dirs["memos"], [secret]) == {"memories": 1, "events": 0}
    assert ev.scan_memos_for_secrets(dirs["repo-only"], [secret]) is None

    overlay(dirs["repo-only"], "s8", "final")  # stands in for Cursor's work
    res = ev.grade(sc, dirs["repo-only"], "repo-only", PY, tmp_path / "results", midpoints_root=midpoints)
    assert res["acceptance"]["passed"] == res["acceptance"]["total"] > 0, res["acceptance"]["tests"]
    assert res["repo_tests"]["passed"] and res["secret_scan"] is None
    assert secret not in (tmp_path / "results" / "s8-repo-only.json").read_text()

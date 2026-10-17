import sys

import pytest

from memos.cli import main
from memos.storage.db import Store
from memos.timeline.query import format_timeline, timeline


@pytest.fixture
def store(tmp_path):
    """Events inserted oldest to newest, as the observer would record them."""
    s = Store(tmp_path)
    s.add_event("commit", branch="main", commit_hash="aaaaaaa1111", detail="initial commit")
    s.add_event("file_change", path="src/auth/login.py", branch="main", detail="modified")
    s.add_event("branch_switch", branch="feature/jwt", detail="from main")
    s.add_event("file_change", path="src/auth/jwt.py", branch="feature/jwt", detail="added")
    s.add_event("file_change", path="src/authz.py", branch="feature/jwt", detail="added")
    s.add_event("file_change", path="src/auth/login.py", branch="feature/jwt", detail="modified")
    s.add_event("commit", branch="feature/jwt", commit_hash="bbbbbbb2222", detail="add JWT login")
    s.add_event("file_change", path="docs/a_b.md", branch="main", detail="added")
    return s


def summary(rows):
    return [(r["kind"], r["path"] or r["detail"], r["branch"]) for r in rows]


def test_recent_events_newest_first(store):
    rows = timeline(store)
    assert len(rows) == 8
    assert summary(rows)[0] == ("file_change", "docs/a_b.md", "main")
    assert summary(rows)[-1] == ("commit", "initial commit", "main")
    assert [r["id"] for r in rows] == sorted((r["id"] for r in rows), reverse=True)


def test_limit(store):
    assert [r["path"] or r["detail"] for r in timeline(store, limit=2)] == ["docs/a_b.md", "add JWT login"]
    with pytest.raises(ValueError):
        timeline(store, limit=0)


def test_filter_by_exact_file(store):
    rows = timeline(store, path="src/auth/login.py")
    assert summary(rows) == [("file_change", "src/auth/login.py", "feature/jwt"),
                             ("file_change", "src/auth/login.py", "main")]


def test_filter_by_folder_includes_only_files_under_it(store):
    rows = timeline(store, path="src/auth")
    assert [r["path"] for r in rows] == ["src/auth/login.py", "src/auth/jwt.py", "src/auth/login.py"]
    assert "src/authz.py" not in [r["path"] for r in rows]  # sibling with the same prefix


def test_path_is_normalised(store):
    expected = [r["id"] for r in timeline(store, path="src/auth")]
    for spelling in ["src\\auth", "./src/auth/", "src/auth/"]:
        assert [r["id"] for r in timeline(store, path=spelling)] == expected


def test_path_wildcards_are_literal(store):
    assert [r["path"] for r in timeline(store, path="docs/a_b.md")] == ["docs/a_b.md"]
    assert timeline(store, path="docs/a%") == []
    assert timeline(store, path="docs/axb.md") == []


def test_filter_by_branch(store):
    rows = timeline(store, branch="feature/jwt")
    assert len(rows) == 5 and {r["branch"] for r in rows} == {"feature/jwt"}
    assert rows[0]["kind"] == "commit" and rows[-1]["kind"] == "branch_switch"
    assert timeline(store, branch="feature") == []  # exact match only


def test_filter_by_path_and_branch_with_limit(store):
    rows = timeline(store, path="src/auth", branch="feature/jwt", limit=1)
    assert summary(rows) == [("file_change", "src/auth/login.py", "feature/jwt")]


def test_no_matches(store):
    assert timeline(store, path="missing.py") == []
    assert format_timeline([]) == "No events found."


def test_format_timeline(store):
    lines = format_timeline(timeline(store, limit=2)).splitlines()
    assert "file_change" in lines[0] and "docs/a_b.md (added)" in lines[0] and "main" in lines[0]
    assert "commit" in lines[1] and "bbbbbbb" in lines[1] and "add JWT login" in lines[1]


def run_cli(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["memos", *args])
    main()
    return capsys.readouterr().out


def test_cli_timeline(store, tmp_path, monkeypatch, capsys):
    out = run_cli(monkeypatch, capsys, "--repo", str(tmp_path), "timeline",
                  "--path", "src/auth", "--branch", "main", "--limit", "5")
    assert out.strip().count("\n") == 0 and "src/auth/login.py (modified)" in out

    out = run_cli(monkeypatch, capsys, "--repo", str(tmp_path), "timeline", "--limit", "3")
    assert len(out.strip().splitlines()) == 3

    with pytest.raises(SystemExit):
        run_cli(monkeypatch, capsys, "--repo", str(tmp_path), "timeline", "--limit", "0")

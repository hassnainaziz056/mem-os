import time

import pytest
from git import Repo

from memos.observer.files import Debouncer, is_ignored
from memos.observer.git_watch import GitTracker, commit_files, uncommitted_files
from memos.observer.watcher import ProjectWatcher
from memos.storage.db import Store


@pytest.fixture
def git_repo(tmp_path):
    """A temporary Git repo on branch `main` with one commit and .memos/ ignored."""
    repo = Repo.init(tmp_path, initial_branch="main")
    with repo.config_writer() as cfg:
        cfg.set_value("user", "name", "Test")
        cfg.set_value("user", "email", "test@example.com")
    (tmp_path / ".gitignore").write_text(".memos/\n")
    repo.index.add([".gitignore"])
    repo.index.commit("initial commit")
    yield repo
    repo.close()


def commit_file(repo: Repo, name: str, message: str) -> str:
    path = repo.working_tree_dir + "/" + name
    with open(path, "a") as f:
        f.write("x\n")
    repo.index.add([name])
    return repo.index.commit(message).hexsha


def events(store: Store, kind: str) -> list:
    return [e for e in store.recent_events(100) if e["kind"] == kind]


def test_ignore_rules():
    for path in [".git/HEAD", ".venv/lib/x.py", "venv/x.py", ".memos/memos.db",
                 "web/node_modules/react/index.js", "memos/__pycache__/db.pyc"]:
        assert is_ignored(path), path
    for path in ["src/app.py", "README.md", "docs/venv-notes.md", "my.memos.txt"]:
        assert not is_ignored(path), path


def test_debouncer_collapses_repeated_saves():
    now = [0.0]
    d = Debouncer(delay=1.0, clock=lambda: now[0])
    d.add("src/app.py", "added")
    for t in (0.2, 0.4, 0.6):
        now[0] = t
        d.add("src/app.py", "modified")
    now[0] = 1.0
    assert d.due() == []  # still being saved within the window
    now[0] = 1.7
    assert d.due() == [("src/app.py", "added")]  # one event, created-then-saved stays "added"
    assert d.due() == []


def test_commit_recorded_with_hash_branch_and_redacted_message(git_repo, tmp_path):
    store = Store(tmp_path)
    tracker = GitTracker(store, git_repo)
    assert tracker.poll() == []  # existing history is not backfilled

    sha = commit_file(git_repo, "app.py", "add login, token=ghp_abcdefghijklmnopqrstuvwxyz0123456789")
    tracker.poll()
    [e] = events(store, "commit")
    assert e["commit_hash"] == sha and e["branch"] == "main"
    assert "add login" in e["detail"] and "ghp_" not in e["detail"]


def test_several_commits_recorded_oldest_first(git_repo, tmp_path):
    store = Store(tmp_path)
    tracker = GitTracker(store, git_repo)
    first = commit_file(git_repo, "a.py", "first")
    second = commit_file(git_repo, "b.py", "second")
    tracker.poll()
    assert [e["commit_hash"] for e in events(store, "commit")] == [second, first]  # newest first


def test_branch_switch_recorded(git_repo, tmp_path):
    store = Store(tmp_path)
    tracker = GitTracker(store, git_repo)
    git_repo.git.checkout("-b", "feature/auth")
    tracker.poll()
    [e] = events(store, "branch_switch")
    assert e["branch"] == "feature/auth" and e["detail"] == "from main"


def test_restart_does_not_duplicate_commits(git_repo, tmp_path):
    store = Store(tmp_path)
    tracker = GitTracker(store, git_repo)
    commit_file(git_repo, "a.py", "before restart")
    tracker.poll()

    restarted = GitTracker(Store(tmp_path), git_repo)
    assert restarted.poll() == []
    commit_file(git_repo, "b.py", "after restart")
    restarted.poll()
    assert [e["detail"] for e in events(store, "commit")] == ["after restart", "before restart"]


def test_watchdog_records_file_change_and_ignores_memos(git_repo, tmp_path):
    watcher = ProjectWatcher(tmp_path, debounce=0.2)
    watcher.start()
    try:
        time.sleep(0.3)
        (tmp_path / "src").mkdir()
        for _ in range(3):  # repeated saves
            (tmp_path / "src" / "app.py").write_text("print('hi')\n")
        (tmp_path / ".memos" / "scratch.txt").write_text("ignored")
        (tmp_path / "node_modules").mkdir()
        (tmp_path / "node_modules" / "lib.js").write_text("ignored")

        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not events(watcher.store, "file_change"):
            watcher.step()
            time.sleep(0.1)
        time.sleep(0.4)
        watcher.step()
    finally:
        watcher.stop()

    changes = events(watcher.store, "file_change")
    assert [e["path"] for e in changes] == ["src/app.py"]
    assert changes[0]["branch"] == "main"


def test_gitignored_files_are_not_recorded(git_repo, tmp_path):
    """Caches and build output the project's .gitignore excludes are not project work."""
    (tmp_path / ".gitignore").write_text(".memos/\ndist/\n*.log\n.pytest_cache/\n")
    watcher = ProjectWatcher(tmp_path, debounce=0)
    for path in ("src/app.py", "dist/bundle.js", "debug.log", ".pytest_cache/v/cache/nodeids"):
        watcher.debouncer.add(path, "modified")
    watcher.step()
    assert [e["path"] for e in events(watcher.store, "file_change")] == ["src/app.py"]


def test_temp_file_created_and_deleted_is_dropped():
    clock = [0.0]
    d = Debouncer(delay=1.0, clock=lambda: clock[0])
    d.add("src/app.py.tmp.123.abc", "added")
    d.add("src/app.py.tmp.123.abc", "deleted")
    d.add("src/app.py", "added")
    clock[0] = 2.0
    assert d.due() == [("src/app.py", "added")]


def test_save_by_rename_of_committed_file_is_modified(git_repo, tmp_path):
    """An editor's atomic save (temp file renamed over a committed file) shows as modified."""
    watcher = ProjectWatcher(tmp_path, debounce=0)
    (tmp_path / ".gitignore").write_text(".memos/\ndist/\n")  # committed in the fixture, now changed
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "new.py").write_text("x = 1\n")
    watcher.debouncer.add(".gitignore", "added")
    watcher.debouncer.add("src/new.py", "added")
    watcher.step()
    got = {e["path"]: e["detail"] for e in events(watcher.store, "file_change")}
    assert got == {".gitignore": "modified", "src/new.py": "added"}


def test_folder_without_git_records_file_changes_only(tmp_path):
    """Beginners' projects often have no Git: watch must still work, just without commits."""
    watcher = ProjectWatcher(tmp_path, debounce=0)
    assert watcher.git is None
    watcher.debouncer.add("main.py", "added")
    watcher.step()
    got = events(watcher.store, "file_change")
    assert [(e["path"], e["detail"], e["branch"]) for e in got] == [("main.py", "added", None)]


# ---- pushes: seen through the local copy of the online branch (origin/main) ----------

@pytest.fixture
def pushed_repo(git_repo, tmp_path_factory):
    """git_repo with an `origin` remote (a bare repo standing in for GitHub), main pushed."""
    remote = Repo.init(tmp_path_factory.mktemp("github") / "task-api.git", bare=True)
    git_repo.create_remote("origin", remote.working_dir)
    git_repo.git.push("-u", "origin", "main")
    yield git_repo
    remote.close()


def test_push_recorded_with_count_and_online_ref(pushed_repo, tmp_path):
    store = Store(tmp_path)
    tracker = GitTracker(store, pushed_repo)
    assert tracker.poll() == []  # an earlier push is not backfilled
    commit_file(pushed_repo, "a.py", "first")
    sha = commit_file(pushed_repo, "b.py", "second")
    tracker.poll()
    assert events(store, "push") == []  # committed only: still just on this computer

    pushed_repo.git.push("origin", "main")
    tracker.poll()
    [e] = events(store, "push")
    assert (e["path"], e["branch"], e["commit_hash"], e["detail"]) == ("origin/main", "main", sha, "2 commits now online")
    assert tracker.poll() == []  # nothing new


def test_push_restart_and_branch_switch_do_not_duplicate(pushed_repo, tmp_path):
    store = Store(tmp_path)
    tracker = GitTracker(store, pushed_repo)
    commit_file(pushed_repo, "a.py", "first")
    pushed_repo.git.push("origin", "main")
    tracker.poll()
    assert len(events(store, "push")) == 1

    restarted = GitTracker(Store(tmp_path), pushed_repo)
    assert restarted.poll() == []
    pushed_repo.git.checkout("-b", "feature/auth")  # a branch with no online copy yet
    restarted.poll()
    pushed_repo.git.checkout("main")  # back to main: following origin/main again is not a push
    restarted.poll()
    assert len(events(store, "push")) == 1


def test_first_push_of_a_new_branch(pushed_repo, tmp_path):
    store = Store(tmp_path)
    pushed_repo.git.checkout("-b", "feature/auth")
    tracker = GitTracker(store, pushed_repo)
    sha = commit_file(pushed_repo, "auth.py", "add auth")
    tracker.poll()
    pushed_repo.git.push("-u", "origin", "feature/auth")
    tracker.poll()
    [e] = events(store, "push")
    assert (e["path"], e["commit_hash"], e["detail"]) == ("origin/feature/auth", sha, "branch now online")


def test_repo_without_remote_never_records_a_push(git_repo, tmp_path):
    store = Store(tmp_path)
    tracker = GitTracker(store, git_repo)
    commit_file(git_repo, "a.py", "local only")
    tracker.poll()
    assert events(store, "push") == []


def test_api_marks_commits_online_or_not(pushed_repo, tmp_path):
    from fastapi.testclient import TestClient

    from memos.api.app import create_app

    store = Store(tmp_path)
    tracker = GitTracker(store, pushed_repo)
    commit_file(pushed_repo, "a.py", "pushed one")
    pushed_repo.git.push("origin", "main")
    commit_file(pushed_repo, "b.py", "not pushed yet")
    tracker.poll()
    store.add_event("commit", branch="feature/x", commit_hash="0" * 40, detail="branch never pushed")

    got = {e["detail"]: e.get("online") for e in TestClient(create_app(tmp_path), base_url="http://127.0.0.1").get("/api/events").json()
           if e["kind"] == "commit"}
    assert got == {"pushed one": True, "not pushed yet": False, "branch never pushed": None}


# ---- which files each commit changed (for "edited, then committed" on the dashboard) --------

def test_commit_files_lists_changed_paths(git_repo, tmp_path):
    root = git_repo.head.commit.hexsha
    (tmp_path / "src").mkdir()
    sha = commit_file(git_repo, "src/app.py", "add app")
    git_repo.index.move(["src/app.py", "src/main.py"])  # a rename lists both names
    git_repo.index.remove([".gitignore"], working_tree=True)
    renamed = git_repo.index.commit("rename and delete").hexsha

    got = commit_files(tmp_path, [sha, renamed, root, "f" * 40])
    assert got[sha]["files"] == ["src/app.py"]  # forward slashes, like file events
    assert sorted(got[renamed]["files"]) == [".gitignore", "src/app.py", "src/main.py"]
    assert got[root]["files"] == [".gitignore"]  # the first commit lists what it added
    assert "f" * 40 not in got  # a commit Git no longer has is left out
    assert got[sha]["committed_at"].startswith(str(git_repo.commit(sha).committed_datetime.year))


def test_commit_files_merge_lists_changes_from_its_first_parent(git_repo, tmp_path):
    git_repo.git.checkout("-b", "feature")
    commit_file(git_repo, "feature.py", "feature work")
    git_repo.git.checkout("main")
    commit_file(git_repo, "main.py", "main work")
    git_repo.git.merge("feature", "--no-ff", "-m", "merge feature")
    merge = git_repo.head.commit.hexsha
    assert commit_files(tmp_path, [merge])[merge]["files"] == ["feature.py"]


def test_commit_files_outside_git_is_empty(tmp_path):
    assert commit_files(tmp_path, ["a" * 40]) == {}


def test_api_gives_each_commit_its_files_and_time(git_repo, tmp_path):
    from fastapi.testclient import TestClient

    from memos.api.app import create_app

    store = Store(tmp_path)
    tracker = GitTracker(store, git_repo)
    sha = commit_file(git_repo, "a.py", "add a")
    tracker.poll()
    store.add_event("commit", branch="main", commit_hash="0" * 40, detail="history rewritten")
    store.add_event("file_change", path="a.py", detail="modified")

    rows = TestClient(create_app(tmp_path), base_url="http://127.0.0.1").get("/api/events").json()
    by = {e["detail"]: e for e in rows}
    assert by["add a"]["files"] == ["a.py"] and by["add a"]["commit_hash"] == sha
    assert by["add a"]["committed_at"]
    assert by["history rewritten"]["files"] is None and by["history rewritten"]["committed_at"] is None
    assert "files" not in by["modified"]  # only commits get them


def test_uncommitted_files_lists_what_git_status_lists(git_repo, tmp_path):
    commit_file(git_repo, "kept.py", "add kept")
    commit_file(git_repo, "moved.py", "add moved")
    assert uncommitted_files(tmp_path) == set()  # clean: nothing to commit

    (tmp_path / "kept.py").write_text((tmp_path / "kept.py").read_text())  # saved, same text
    (tmp_path / ".gitignore").write_text(".memos/\nbuild/\n")  # changed
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "new.py").write_text("x\n")  # new, untracked
    (tmp_path / "build").mkdir()
    (tmp_path / "build" / "out.js").write_text("x\n")  # ignored by Git
    git_repo.index.move(["moved.py", "renamed.py"])  # staged rename: both names
    assert uncommitted_files(tmp_path) == {".gitignore", "src/new.py", "moved.py", "renamed.py"}


def test_uncommitted_files_outside_git_is_none(tmp_path):
    assert uncommitted_files(tmp_path) is None


def test_api_marks_file_changes_uncommitted_or_not(git_repo, tmp_path):
    from fastapi.testclient import TestClient

    from memos.api.app import create_app

    store = Store(tmp_path)
    commit_file(git_repo, "same.py", "add same")
    commit_file(git_repo, "changed.py", "add changed")
    (tmp_path / "changed.py").write_text("edited\n")
    store.add_event("file_change", path="same.py", detail="modified")  # saved, nothing changed
    store.add_event("file_change", path="changed.py", detail="modified")
    store.add_event("commit", branch="main", commit_hash=git_repo.head.commit.hexsha, detail="add changed")

    rows = TestClient(create_app(tmp_path), base_url="http://127.0.0.1").get("/api/events").json()
    got = {e["path"]: e.get("uncommitted") for e in rows if e["kind"] == "file_change"}
    assert got == {"same.py": False, "changed.py": True}
    assert all("uncommitted" not in e for e in rows if e["kind"] == "commit")


# ---- Windows reports a read as "modified": only real edits are recorded --------------------

def _report(watcher, path: str) -> list:
    """What watchdog does on Windows for a read, a touch or a save: one "modified" for the path."""
    watcher.debouncer.add(path, "modified")
    watcher.step()
    return [e["path"] for e in events(watcher.store, "file_change")]


def test_reading_an_old_file_is_not_an_edit(git_repo, tmp_path):
    import os

    notes = tmp_path / "notes.md"
    notes.write_text("old text\n")
    yesterday = time.time() - 24 * 3600
    os.utime(notes, (yesterday, yesterday))  # last written yesterday, only read now
    watcher = ProjectWatcher(tmp_path, debounce=0)
    assert _report(watcher, "notes.md") == []


def test_second_report_without_a_new_write_is_not_an_edit(git_repo, tmp_path):
    watcher = ProjectWatcher(tmp_path, debounce=0)
    (tmp_path / "app.py").write_text("v1\n")
    assert _report(watcher, "app.py") == ["app.py"]  # a real save
    assert _report(watcher, "app.py") == ["app.py"]  # then an assistant reads it: same write time


def test_saving_the_same_text_again_is_not_an_edit(git_repo, tmp_path):
    import os

    watcher = ProjectWatcher(tmp_path, debounce=0)
    app = tmp_path / "app.py"
    app.write_text("v1\n")
    assert _report(watcher, "app.py") == ["app.py"]
    app.write_text("v1\n")
    os.utime(app, (time.time() + 5, time.time() + 5))  # a new write time, the same text
    assert _report(watcher, "app.py") == ["app.py"]
    app.write_text("v2\n")
    os.utime(app, (time.time() + 10, time.time() + 10))
    assert _report(watcher, "app.py") == ["app.py", "app.py"]  # a real change is recorded


def test_rewriting_a_committed_file_unchanged_is_not_an_edit(git_repo, tmp_path):
    """First sight of a file: compared with the last commit (a tool rewriting AGENTS.md as it was)."""
    (tmp_path / "AGENTS.md").write_text("rules\n")
    git_repo.git.add("AGENTS.md")  # the git command line, so line endings follow Git's rules
    git_repo.git.commit("-m", "add rules")
    watcher = ProjectWatcher(tmp_path, debounce=0)
    (tmp_path / "AGENTS.md").write_text("rules\n")  # rewritten now, same text
    assert _report(watcher, "AGENTS.md") == []
    (tmp_path / "AGENTS.md").write_text("rules\nmore\n")
    assert _report(watcher, "AGENTS.md") == ["AGENTS.md"]


def test_folder_without_git_skips_unchanged_saves_too(tmp_path):
    import os

    watcher = ProjectWatcher(tmp_path, debounce=0)
    (tmp_path / "main.py").write_text("print(1)\n")
    assert _report(watcher, "main.py") == ["main.py"]
    os.utime(tmp_path / "main.py", (time.time() + 5, time.time() + 5))  # touched, same text
    assert _report(watcher, "main.py") == ["main.py"]

import time

import pytest
from git import Repo

from memos.observer.files import Debouncer, is_ignored
from memos.observer.git_watch import GitTracker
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

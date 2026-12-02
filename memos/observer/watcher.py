"""Main observer loop: watchdog file events + Git polling, written through Store.add_event."""
import time
from pathlib import Path

from git.exc import InvalidGitRepositoryError, NoSuchPathError
from watchdog.observers import Observer

from memos.observer.files import ChangeHandler, Debouncer
from memos.observer.git_watch import GitTracker
from memos.storage.db import Store


class ProjectWatcher:
    """Wires file and Git detection to the project's existing events table.

    Only the thread that calls `step()` writes to the Store (SQLite connections are
    single-threaded); the watchdog thread just queues paths in the Debouncer.
    """

    def __init__(self, repo_path: str | Path, debounce: float = 1.0):
        self.store = Store(repo_path)
        self.debouncer = Debouncer(debounce)
        try:
            self.git = GitTracker(self.store)
        except (InvalidGitRepositoryError, NoSuchPathError):
            self.git = None  # not a Git project: record file changes only (no commits or branches)
        self.observer = Observer()
        self.observer.schedule(ChangeHandler(self.store.repo, self.debouncer),
                               str(self.store.repo), recursive=True)

    def start(self) -> None:
        self.observer.start()

    def stop(self) -> None:
        self.observer.stop()
        self.observer.join()

    def step(self) -> list[int]:
        """Flush settled file changes and check Git once; return the new event ids."""
        changes = self.debouncer.due()
        skip = self._git_ignored([path for path, _ in changes])
        branch = self.git.branch if self.git else None
        ids = [self.store.add_event("file_change", path=path, branch=branch,
                                    detail=self._real_action(path, action))
               for path, action in changes if path not in skip]
        return ids + (self.git.poll() if self.git else [])

    def _real_action(self, path: str, action: str) -> str:
        """Editors often save by writing a temp file and renaming it over the original, which
        looks like "added"; a file the last commit already has was really "modified"."""
        if action != "added" or not self.git:
            return action
        try:
            self.git.repo.head.commit.tree[path]
            return "modified"
        except Exception:  # noqa: BLE001 - not in the last commit, or no commits yet
            return action

    def _git_ignored(self, paths: list[str]) -> set[str]:
        """Paths the project's .gitignore excludes (caches, build output); they are not project work."""
        if not paths or not self.git:
            return set()
        try:
            return set(self.git.repo.ignored(*paths))
        except Exception:  # noqa: BLE001 - never lose events because git check-ignore failed
            return set()


def run(repo_path: str | Path, interval: float = 1.0, debounce: float = 1.0) -> None:
    """Watch the repository until interrupted (Ctrl+C)."""
    watcher = ProjectWatcher(repo_path, debounce)
    watcher.start()
    print(f"MEM-OS watching {watcher.store.repo} (Ctrl+C to stop)")
    if not watcher.git:
        print("  This folder does not use Git, so only file changes are recorded (no commits or branches).\n"
              "  To record saved versions too, run `git init` here and restart `memos watch`.")
    try:
        while True:
            watcher.step()
            time.sleep(interval)
    except KeyboardInterrupt:
        pass
    finally:
        watcher.stop()

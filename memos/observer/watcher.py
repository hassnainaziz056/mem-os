"""Main observer loop: watchdog file events + Git polling, written through Store.add_event."""
import hashlib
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

    # A file first seen with a last-write time older than this was read or touched, not written:
    # a real save sets the last-write time to "now", and it reaches step() within a few seconds.
    FRESH_SECONDS = 60

    def __init__(self, repo_path: str | Path, debounce: float = 1.0):
        self.store = Store(repo_path)
        self.debouncer = Debouncer(debounce)
        self._seen: dict[str, tuple[int, str | None]] = {}  # path -> (last-write time ns, fingerprint)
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
        ids = []
        for path, action in changes:
            if path in skip:
                continue
            action = self._real_action(path, action)
            if not self._content_changed(path, action):
                continue  # read, touched or saved with the same text: not an edit
            ids.append(self.store.add_event("file_change", path=path, branch=branch, detail=action))
        return ids + (self.git.poll() if self.git else [])

    def _content_changed(self, path: str, action: str) -> bool:
        """Whether a "modified" from the system is a real edit. Windows reports a read (last-access
        time), an attribute or a permission change as "modified" too, and editors and assistants
        sometimes rewrite a file with the same text. Those change nothing, so they are dropped:

        1. the last-write time did not move since this file was last seen, or the file is first seen
           with an old last-write time: it was read or touched, not written (cheap: no file read);
        2. otherwise the contents are compared with what was seen last, or the first time with the
           last commit's copy: the same text is not an edit.

        Created and deleted files always count; they also reset what is remembered for the path."""
        full = self.store.repo / path
        try:
            mtime = full.stat().st_mtime_ns
        except OSError:  # gone already (deleted, or a temp file): nothing to compare
            self._seen.pop(path, None)
            return True
        if action != "modified":
            self._seen[path] = (mtime, self._fingerprint(path))
            return True
        seen = self._seen.get(path)
        if seen is not None and seen[0] == mtime:
            return False
        if seen is None and time.time() - mtime / 1e9 > self.FRESH_SECONDS:
            return False
        new = self._fingerprint(path)
        old = seen[1] if seen is not None else self._committed_fingerprint(path)
        self._seen[path] = (mtime, new)
        return new is None or new != old

    def _fingerprint(self, path: str) -> str | None:
        """The file's Git blob id, after Git's own line-ending rules, so it can be compared with the
        last commit; a plain SHA-1 of the bytes outside Git. None when the file cannot be read."""
        try:
            if self.git:
                return self.git.repo.git.hash_object(path)
            return hashlib.sha1((self.store.repo / path).read_bytes()).hexdigest()
        except Exception:  # noqa: BLE001 - unreadable or locked: treat it as changed
            return None

    def _committed_fingerprint(self, path: str) -> str | None:
        """The blob id of the path in the last commit, or None (not tracked, no Git, no commits)."""
        if not self.git:
            return None
        try:
            return self.git.repo.head.commit.tree[path].hexsha
        except Exception:  # noqa: BLE001 - not in the last commit, or no commits yet
            return None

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

"""File-change detection: watchdog handler, ignore rules and save debouncing."""
import threading
import time
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler

IGNORED_DIRS = {".git", ".venv", "venv", ".memos", "node_modules", "__pycache__"}


def relative_path(repo: Path, path: str | Path) -> str | None:
    """Repo-relative path with forward slashes, or None if outside the repo."""
    try:
        return Path(path).resolve().relative_to(repo).as_posix()
    except ValueError:
        return None


def is_ignored(rel_path: str) -> bool:
    """True if any folder in the path is one we never watch (at any depth)."""
    return any(part in IGNORED_DIRS for part in rel_path.split("/"))


class Debouncer:
    """Collects file changes and releases each path once it has been quiet for `delay` seconds.

    Editors often write a file several times per save; this turns that burst into one event.
    Thread-safe: watchdog calls `add` from its own thread, the watcher loop calls `due`.
    """

    def __init__(self, delay: float = 1.0, clock=time.monotonic):
        self.delay = delay
        self.clock = clock
        self._pending: dict[str, tuple[str, float]] = {}  # path -> (action, last_seen)
        self._lock = threading.Lock()

    def add(self, path: str, action: str) -> None:
        with self._lock:
            previous = self._pending.get(path)
            # a file created and then saved again within the window is still "added"
            if previous and previous[0] == "added" and action == "modified":
                action = "added"
            # created and deleted within the window (an editor's temp file): it never really existed
            if previous and previous[0] == "added" and action == "deleted":
                del self._pending[path]
                return
            self._pending[path] = (action, self.clock())

    def due(self) -> list[tuple[str, str]]:
        """Return and forget the (path, action) pairs that have been quiet long enough."""
        now = self.clock()
        with self._lock:
            ready = [(p, a) for p, (a, t) in self._pending.items() if now - t >= self.delay]
            for p, _ in ready:
                del self._pending[p]
        return sorted(ready)


class ChangeHandler(FileSystemEventHandler):
    """Feeds watchdog file events (not folders) into a Debouncer."""

    ACTIONS = {"created": "added", "modified": "modified", "deleted": "deleted"}

    def __init__(self, repo: Path, debouncer: Debouncer):
        self.repo = repo
        self.debouncer = debouncer

    def _record(self, path: str, action: str) -> None:
        rel = relative_path(self.repo, path)
        if rel and not is_ignored(rel):
            self.debouncer.add(rel, action)

    def on_any_event(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return
        if event.event_type == "moved":
            self._record(event.src_path, "deleted")
            self._record(event.dest_path, "added")
        elif event.event_type in self.ACTIONS:
            self._record(event.src_path, self.ACTIONS[event.event_type])

"""Main observer loop: watchdog file events + Git polling, written through Store.add_event."""
import time
from pathlib import Path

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
        self.git = GitTracker(self.store)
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
        ids = [self.store.add_event("file_change", path=path, branch=self.git.branch, detail=action)
               for path, action in self.debouncer.due()]
        return ids + self.git.poll()


def run(repo_path: str | Path, interval: float = 1.0, debounce: float = 1.0) -> None:
    """Watch the repository until interrupted (Ctrl+C)."""
    watcher = ProjectWatcher(repo_path, debounce)
    watcher.start()
    print(f"MEM-OS watching {watcher.store.repo} (Ctrl+C to stop)")
    try:
        while True:
            watcher.step()
            time.sleep(interval)
    except KeyboardInterrupt:
        pass
    finally:
        watcher.stop()

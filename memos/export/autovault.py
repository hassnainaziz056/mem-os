"""Keep every project's Obsidian vault up to date by itself, so nobody has to run `memos obsidian`.

After each write to a project's memory (a memory saved, a task finished, a file change or commit
recorded), a refresh of <project>/.memos/vault is scheduled DELAY seconds later. More writes in
that time push it back, so a burst of changes costs one export, not one per change. The export runs
in a background thread and never raises: a vault problem must never stop memory from being saved.

Several MEM-OS processes can serve one project (the MCP server, the API, `memos watch`), so a
lock file makes sure only one of them writes the vault at a time.

Off switch: set MEMOS_AUTO_VAULT=0. Short-lived commands that exit straight away (e.g. a single
`memos` CLI call) end before the refresh runs; the long-running ones do the refreshing.
"""
import os
import sys
import threading
import time
from pathlib import Path

DELAY = 10.0        # seconds of quiet before the vault is refreshed
STALE_LOCK = 120.0  # a lock older than this was left by a process that died mid-export

_timers: dict[str, threading.Timer] = {}
_guard = threading.Lock()


def enabled() -> bool:
    return os.environ.get("MEMOS_AUTO_VAULT", "1").strip().lower() not in {"0", "off", "false", "no"}


def schedule(repo: str | Path, delay: float | None = None) -> None:
    """Refresh the vault of `repo` after `delay` seconds without new writes."""
    if not enabled():
        return
    repo = Path(repo)
    key = os.path.normcase(str(repo))
    with _guard:
        old = _timers.get(key)
        if old is not None:
            old.cancel()
        timer = threading.Timer(DELAY if delay is None else delay, _run, args=(repo, key))
        timer.daemon = True  # never keeps a process alive just to write the vault
        _timers[key] = timer
        timer.start()


def _run(repo: Path, key: str) -> None:
    with _guard:
        if _timers.get(key) is threading.current_thread():
            del _timers[key]
    if refresh(repo) is False:  # another process is exporting: try again a little later
        schedule(repo)


def _take_lock(lock: Path) -> int | None:
    for _ in range(2):
        try:
            return os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime < STALE_LOCK:
                    return None
                lock.unlink()
            except OSError:
                return None
        except OSError:
            return None
    return None


def refresh(repo: str | Path):
    """Export the vault now. Returns the VaultResult, False if another process holds the lock,
    or None if the export failed (the reason is printed to stderr, nothing is raised)."""
    from memos.export.obsidian import export_vault
    from memos.storage.db import Store

    repo = Path(repo)
    memos_dir = repo / ".memos"
    if not memos_dir.is_dir():
        return None
    lock = memos_dir / "vault.lock"
    fd = _take_lock(lock)
    if fd is None:
        return False
    store = None
    try:
        store = Store(repo)  # its own connection: this runs in a background thread
        return export_vault(store)
    except Exception as e:  # noqa: BLE001 - see module docstring
        print(f"MEM-OS: could not refresh the Obsidian vault of {repo}: {e}", file=sys.stderr)
        return None
    finally:
        if store is not None:
            store.conn.close()
        os.close(fd)
        try:
            lock.unlink()
        except OSError:
            pass

"""The Obsidian vault keeps itself up to date after every save (memos/export/autovault.py)."""
import os
import time

import pytest

from memos import service
from memos.export import autovault
from memos.storage.db import Store


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv("MEMOS_AUTO_VAULT", "1")


def wait_for(check, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        if check():
            return True
        time.sleep(0.1)
    return False


def test_every_save_asks_for_a_refresh(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(autovault, "schedule", lambda repo, delay=None: asked.append(repo))
    store = Store(tmp_path)
    service.save_memory(store, "decision", "Use SQLite for local storage")
    store.add_event("file_change", path="app.py", detail="modified")
    assert asked == [tmp_path.resolve(), tmp_path.resolve()]


def test_vault_is_written_without_running_memos_obsidian(tmp_path, on, monkeypatch):
    monkeypatch.setattr(autovault, "DELAY", 0.2)
    store = Store(tmp_path)
    service.save_memory(store, "decision", "Use SQLite for local storage")
    memories = tmp_path / ".memos" / "vault" / "memories"
    assert wait_for(lambda: memories.is_dir() and any(memories.iterdir()))
    assert not (tmp_path / ".memos" / "vault.lock").exists()   # lock released
    store.conn.close()


def test_a_burst_of_saves_costs_one_export(tmp_path, on, monkeypatch):
    runs = []
    monkeypatch.setattr(autovault, "refresh", lambda repo: runs.append(repo))
    for _ in range(5):
        autovault.schedule(tmp_path, delay=0.3)
    assert wait_for(lambda: runs, 5)
    time.sleep(0.5)
    assert len(runs) == 1


def test_off_switch(tmp_path, monkeypatch):
    monkeypatch.setenv("MEMOS_AUTO_VAULT", "0")
    autovault.schedule(tmp_path, delay=0)
    assert not autovault._timers


def test_only_one_process_writes_at_a_time(tmp_path):
    Store(tmp_path).conn.close()
    lock = tmp_path / ".memos" / "vault.lock"
    lock.write_text("")
    assert autovault.refresh(tmp_path) is False                  # someone else is exporting
    old = time.time() - autovault.STALE_LOCK - 5
    os.utime(lock, (old, old))
    assert autovault.refresh(tmp_path)                           # a stale lock is cleared
    assert not lock.exists()


def test_a_vault_problem_never_breaks_saving(tmp_path, capsys):
    Store(tmp_path).conn.close()
    vault = tmp_path / ".memos" / "vault"
    vault.mkdir()
    (vault / "my own notes.md").write_text("not made by MEM-OS")
    assert autovault.refresh(tmp_path) is None                   # refuses to touch the folder
    assert "could not refresh" in capsys.readouterr().err
    assert (vault / "my own notes.md").exists()

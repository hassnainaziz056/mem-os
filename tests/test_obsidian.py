"""`memos obsidian`: memory, files and commits exported as linked Markdown notes."""
import json
import sys

import pytest
from git import Repo

from memos import service
from memos.cli import main
from memos.export.obsidian import MARKER, export_vault
from memos.storage.db import Store


@pytest.fixture
def project(tmp_path):
    """A Git project with a few files, two commits, observer events and memories that mention them."""
    repo = Repo.init(tmp_path, initial_branch="main")
    with repo.config_writer() as cfg:
        cfg.set_value("user", "name", "Test")
        cfg.set_value("user", "email", "test@example.com")
    (tmp_path / ".gitignore").write_text(".memos/\n")
    (tmp_path / "app" / "models").mkdir(parents=True)
    (tmp_path / "app" / "db.py").write_text("db\n")
    (tmp_path / "app" / "models" / "task.py").write_text("task\n")
    (tmp_path / "README.md").write_text("readme\n")
    repo.index.add([".gitignore", "app/db.py", "app/models/task.py", "README.md"])
    first = repo.index.commit("initial app").hexsha
    (tmp_path / "app" / "models" / "task.py").write_text("task owner\n")
    repo.index.add(["app/models/task.py"])
    second = repo.index.commit("Record the owner of new tasks").hexsha
    repo.close()

    store = Store(tmp_path)
    store.add_event("commit", branch="main", commit_hash=first, detail="initial app")
    store.add_event("file_change", path="app/models/task.py", branch="main", detail="modified")
    store.add_event("commit", branch="main", commit_hash=second, detail="Record the owner of new tasks")
    old = service.save_memory(store, "decision", "Keep the owner in app/models/task.py", "claude-code").id
    service.save_memory(store, "decision", f"Owner moved to the routes; models (app/models/) stay free of auth. "
                                           f"Reverted in commit {second[:7]}.", "claude-code", supersedes=old)
    service.save_memory(store, "error", "Importing get_current_user in app/models/task.py causes a circular import.",
                        "claude-code")
    service.add_task(store, "Finish the initial app: owners for every task.", "claude-code")
    yield store, tmp_path, first, second
    store.conn.close()


def read(vault, note):
    return (vault / (note + ".md")).read_text(encoding="utf-8")


def memory_note(vault, id):
    [path] = (vault / "memories").glob(f"M{id} *.md")
    return path.read_text(encoding="utf-8")


def test_vault_links_memories_files_folders_and_commits(project):
    store, root, first, second = project
    r = export_vault(store)
    vault = root / ".memos" / "vault"
    assert r.path == vault and r.memories == 4 and r.commits == 2 and r.branches == 1

    # the newer decision links to the folder it mentions, the commit, and the note it replaced
    new = memory_note(vault, 2)
    assert "[[files/app/models|app/models/]]" in new
    assert f"[[commits/{second[:7]}|{second[:7]}]]" in new
    assert "- Replaces: [[memories/M1 Decision - Keep the owner in app models task.py]]" in new
    assert "Kind: [[Decisions]]" in new
    # the old one says it was replaced and must not be relied on
    old = memory_note(vault, 1)
    assert "(replaced)" in old and "Replaced by: [[memories/M2 " in old and "do not rely on it" in old

    # file -> folder -> folder -> overview, and the file lists who mentions it and which commits changed it
    task = read(vault, "files/app/models/task.py")
    assert "- In: [[files/app/models|app/models/]]" in task
    assert "[[memories/M1 " in task and "[[memories/M3 " in task
    assert f"[[commits/{second[:7]}|{second[:7]}]] Record the owner of new tasks" in task
    assert "- In: [[files/app|app/]]" in read(vault, "files/app/models")
    assert "- In: [[Project overview]]" in read(vault, "files/app")
    assert "- In: [[Project overview]]" in read(vault, "files/README.md")

    # commit -> branch and files; branch lists commits
    commit = read(vault, f"commits/{second[:7]}")
    assert "[[branches/main|main]]" in commit and "[[files/app/models/task.py|app/models/task.py]]" in commit
    assert f"[[commits/{first[:7]}|{first[:7]}]] initial app" in read(vault, "branches/main")

    # hubs: current vs history, and the overview shows the whole structure and the brief
    decisions = read(vault, "Decisions")
    assert decisions.index("## Current") < decisions.index("[[memories/M2 ") < decisions.index("## History")
    overview = read(vault, "Project overview")
    for link in ("[[Decisions]]", "[[Failed attempts]]", "[[Handoff brief]]", "[[files/app|app/]]",
                 "  - [[files/app/db.py|db.py]]", "[[files/README.md|README.md]]", "[[files/_.gitignore|.gitignore]]"):
        assert link in overview
    assert "circular import" in read(vault, "Handoff brief")
    graph = json.loads((vault / ".obsidian" / "graph.json").read_text())
    assert {"query": "tag:#memos/error", "color": {"a": 1, "rgb": 0xDC2626}} in graph["colorGroups"]


def test_plain_words_are_not_links(project):
    store, root, *_ = project
    export_vault(store)
    task = memory_note(root / ".memos" / "vault", 4)  # "Finish the initial app: ..." - "app" is just a word
    assert "files/" not in task


def test_export_again_replaces_old_notes_and_keeps_obsidian_settings(project):
    store, root, *_ = project
    vault = root / ".memos" / "vault"
    export_vault(store)
    (vault / "memories" / "M99 stale.md").write_text("old")
    (vault / ".obsidian" / "graph.json").write_text('{"mine": true}')
    (vault / ".obsidian" / "app.json").write_text("{}")
    export_vault(store)
    assert not (vault / "memories" / "M99 stale.md").exists()
    assert (vault / ".obsidian" / "graph.json").read_text() == '{"mine": true}'
    assert (vault / ".obsidian" / "app.json").exists()
    assert "Project overview.md" in json.loads((vault / MARKER).read_text())["notes"]


def test_refuses_a_folder_it_did_not_create(project, tmp_path_factory):
    store, *_ = project
    other = tmp_path_factory.mktemp("notes")
    (other / "my notes.md").write_text("keep me")
    with pytest.raises(ValueError, match="not created by `memos obsidian`"):
        export_vault(store, other)
    assert (other / "my notes.md").read_text() == "keep me"


def test_secrets_never_reach_the_vault(project):
    store, root, *_ = project
    service.save_memory(store, "state_note", "Staging key sk-proj-" + "a1" * 16 + " and DB_PASSWORD=hunter22",
                        "developer")
    export_vault(store)
    text = "".join(p.read_text(encoding="utf-8") for p in (root / ".memos" / "vault").rglob("*.md"))
    assert "a1a1a1a1" not in text and "hunter22" not in text and "[REDACTED" in text


def test_works_without_git(tmp_path):
    store = Store(tmp_path)
    store.add_event("file_change", path="src/main.py", detail="added")
    service.save_memory(store, "requirement", "src/main.py must stay small", "developer")
    r = export_vault(store)
    assert (r.files, r.folders, r.commits) == (1, 1, 0)
    assert "[[files/src/main.py|src/main.py]]" in memory_note(r.path, 1)
    store.conn.close()


def test_cli(project, monkeypatch, capsys):
    store, root, *_ = project
    monkeypatch.setattr(sys, "argv", ["memos", "--repo", str(root), "obsidian"])
    main()
    out = capsys.readouterr().out
    assert "Obsidian vault written to" in out and "4 memories" in out
    assert (root / ".memos" / "vault" / "Project overview.md").exists()

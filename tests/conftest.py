import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest


@pytest.fixture(autouse=True)
def separate_project_list(tmp_path_factory, monkeypatch):
    """Tests never touch the real ~/.memos/projects.json."""
    monkeypatch.setenv("MEMOS_HOME", str(tmp_path_factory.mktemp("memos-home")))
    # no background vault exports writing into test folders; tests/test_autovault.py turns it on
    monkeypatch.setenv("MEMOS_AUTO_VAULT", "0")

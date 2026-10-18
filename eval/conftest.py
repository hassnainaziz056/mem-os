"""Keep MEM-OS's own test run (`pytest` in the mem-os folder) away from the evaluation code.

eval/ has its own pytest.ini; run its self-tests with `cd eval && .venv/Scripts/python -m pytest`.
"""
from pathlib import Path

_MEMOS_ROOT = Path(__file__).resolve().parent.parent


def pytest_ignore_collect(collection_path, config):
    return config.rootpath == _MEMOS_ROOT

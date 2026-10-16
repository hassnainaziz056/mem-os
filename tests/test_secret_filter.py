from tests.secret_corpus import negatives, positives
from tests.secret_report import evaluate

# Day 2 baseline (16 Oct 2026): 20/40 caught, 5/40 false positives.
# Day 3 (16 Oct 2026): 40/40 caught, 0/40 false positives.
# Raise BASELINE_CAUGHT / lower BASELINE_FP as the filter improves; never the other way.
BASELINE_CAUGHT = 40
BASELINE_FP = 0
TARGET_RECALL = 0.90  # Day 3 goal from the 15-day plan


def test_corpus_size():
    assert len(positives()) == 40
    assert len(negatives()) == 40


def test_corpus_is_deterministic():
    assert positives() == positives()


def test_no_regression_from_baseline():
    res = evaluate()
    assert res["caught"] >= BASELINE_CAUGHT
    assert len(res["false_positives"]) <= BASELINE_FP


def test_day3_target():
    res = evaluate()
    assert res["caught"] / res["total"] >= TARGET_RECALL
    assert not res["false_positives"]


def test_private_key_is_blocked_by_mcp_tools(tmp_path, monkeypatch):
    from memos.mcp import server

    monkeypatch.setattr(server, "_store", None)
    monkeypatch.setenv("MEMOS_REPO", str(tmp_path))
    key = [text for cat, text, _ in positives() if cat == "private_key"][0]
    assert server.save_memory("decision", key).startswith("Not saved")
    assert server.add_task(key).startswith("Not saved")
    assert server.store().list_memories(status=None) == []
    assert "Secrets redacted" in server.save_memory("decision", "DB_PASSWORD=" + "x9" * 6)


# Lines written after the filter, to check it isn't just fitted to the corpus above.
UNSEEN_CLEAN = [
    'token = request.headers["Authorization"]',
    "password = getpass()",
    "max_tokens: 1500",
    "api_key: ${OPENAI_API_KEY}",
    "password: <your-password-here>",
    "auth_token: undefined",
    "DB_PASSWORD={{ secrets.DB_PASSWORD }}",
    'secret = os.environ["SECRET"]',
]
UNSEEN_SECRETS = [
    ('SECRET_KEY = "django-insecure-8f3k2mzq9x"', "django-insecure-8f3k2mzq9x"),
    ("client_secret: q8Zr4LmN2pX7vB1t", "q8Zr4LmN2pX7vB1t"),
]


def test_unseen_lines():
    from memos.security.secrets import redact

    for text in UNSEEN_CLEAN:
        assert redact(text)[0] == text, text
    for text, value in UNSEEN_SECRETS:
        assert value not in redact(text)[0], text

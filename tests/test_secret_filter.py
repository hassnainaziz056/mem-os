import pytest

from tests.secret_corpus import negatives, positives
from tests.secret_report import evaluate

# Day 2 baseline (16 Oct 2026): 20/40 caught, 5/40 false positives.
# Raise BASELINE_CAUGHT / lower BASELINE_FP as the filter improves; never the other way.
BASELINE_CAUGHT = 20
BASELINE_FP = 5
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


@pytest.mark.xfail(reason="Day 3 target: >= 90% recall and 0 false positives", strict=False)
def test_day3_target():
    res = evaluate()
    assert res["caught"] / res["total"] >= TARGET_RECALL
    assert not res["false_positives"]

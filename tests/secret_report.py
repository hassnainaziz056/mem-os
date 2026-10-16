"""Print the secret filter's detection rate and false positives on the test set.

Run: python tests/secret_report.py
"""
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from memos.security.secrets import redact  # noqa: E402
from tests.secret_corpus import negatives, positives  # noqa: E402


def evaluate() -> dict:
    by_cat: dict[str, list[bool]] = defaultdict(list)
    for cat, text, value in positives():
        clean, _ = redact(text)
        by_cat[cat].append(value not in clean)
    false_positives = []
    for text in negatives():
        clean, found = redact(text)
        if clean != text:
            false_positives.append((text, clean, found))
    caught = sum(sum(v) for v in by_cat.values())
    total = sum(len(v) for v in by_cat.values())
    return {"by_cat": dict(by_cat), "caught": caught, "total": total,
            "false_positives": false_positives, "negatives": len(negatives())}


def main() -> None:
    res = evaluate()
    print(f"{'category':<22} caught")
    for cat, hits in sorted(res["by_cat"].items()):
        mark = "" if all(hits) else "   <-- missed"
        print(f"{cat:<22} {sum(hits)}/{len(hits)}{mark}")
    recall = res["caught"] / res["total"]
    fp = len(res["false_positives"])
    print(f"\nDetection rate (recall): {res['caught']}/{res['total']} = {recall:.0%}")
    print(f"False positives:         {fp}/{res['negatives']} = {fp / res['negatives']:.0%}")
    for text, clean, found in res["false_positives"]:
        print(f"  FP [{', '.join(found)}]: {text!r} -> {clean!r}")


if __name__ == "__main__":
    main()

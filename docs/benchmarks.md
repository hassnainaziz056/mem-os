# Benchmarks

Measured results for the report. Each section says how to re-run it, so numbers can be refreshed after changes.

## Secret filter (Days 2 and 3)
Re-run: `python tests/secret_report.py`. The test set is 40 generated fake secrets (20 types) and 40 clean lines.

| Version | Detection (recall) | False positives |
|---------|--------------------|-----------------|
| v0.1 (Day 2 baseline) | 20/40 (50%) | 5/40 (12%) |
| v0.2 (Day 3) | 40/40 (100%) | 0/40 (0%) |

Caveat: the test set was written alongside the filter, so this is an optimistic score. A blind test set written by a teammate is still to do (see `challenges.md`).

## Handoff Builder (Day 6)
Re-run: `python tests/handoff_benchmark.py`. The fake project (seed 7) has 169 active memories across 5 areas (auth, payments, ui, database, deploy), 36 superseded/rejected/done memories and 150 events. v2 uses its default budget of 1,500 tokens (estimated as characters / 4).

| Task | Version | Size (chars) | ~Tokens | Memories shown | On-topic decisions | Stale memories shown |
|------|---------|--------------|---------|----------------|--------------------|----------------------|
| fix the auth login flow | v1 | 10,673 | 2,669 | 84 | 1/1 (100%) | 0 |
| fix the auth login flow | v2 | 5,883 | 1,471 | 48 | 10/10 (100%) | 0 |
| payments refund handling | v1 | 17,506 | 4,377 | 142 | 7/58 (12%) | 0 |
| payments refund handling | v2 | 5,855 | 1,464 | 47 | 7/7 (100%) | 0 |
| database migration script | v1 | 20,617 | 5,155 | 169 | 16/58 (28%) | 0 |
| database migration script | v2 | 5,902 | 1,476 | 47 | 12/14 (86%) | 0 |
| (no task) | v1 | 20,569 | 5,143 | 169 | n/a | 0 |
| (no task) | v2 | 5,860 | 1,465 | 48 | n/a | 0 |

Findings:
- v2 always stays within the budget; v1 grows with the project (up to 5,155 tokens here), so v2 is 45 to 72% smaller.
- v2's decisions are on topic (86 to 100%) where v1's were mostly unrelated (12 to 28%) once its keyword filter matched nothing and it fell back to everything.
- Neither version shows superseded, rejected or done memories. v2 also moves unconfirmed (needs_review) memories into their own clearly marked section.
- Limitation: keyword ranking matched "script" in two deploy decisions for the database task. This is the case semantic retrieval (embeddings) should fix; re-run this benchmark after `memos/retrieval/rank` switches to embeddings.

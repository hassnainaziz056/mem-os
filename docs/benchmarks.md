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

## Handoff Builder with embeddings (v3)
Re-run: `python tests/handoff_benchmark.py` (same fake project and 1,500-token budget). v3 is v2 with `memos/retrieval/rank` switched to embeddings (all-MiniLM-L6-v2, cosine similarity, scores below 0.25 count as unrelated). Three reworded tasks were added that share few words with the memories they need.

| Task | v1 on-topic | v2 (keywords) on-topic | v3 (embeddings) on-topic | v3 ~tokens |
|------|-------------|------------------------|--------------------------|------------|
| fix the auth login flow | 1/1 (100%) | 10/10 (100%) | 10/10 (100%) | 1,478 |
| payments refund handling | 7/58 (12%) | 7/7 (100%) | 7/7 (100%) | 1,479 |
| database migration script | 16/58 (28%) | 12/14 (86%) | 7/10 (70%) | 1,472 |
| users cannot sign in after their session expires | 10/58 (17%) | 4/8 (50%) | 10/10 (100%) | 1,464 |
| customers want their money back | 0/4 (0%) | 0/1 (0%) | 3/3 (100%) | 1,473 |
| change the table schema and add an index | 5/5 (100%) | 4/4 (100%) | 5/5 (100%) | 1,465 |

Findings:
- Reworded tasks are where embeddings matter: v3 is 100% on topic for all three, where keywords got 50%, 0% and 100% (for "money back", keywords found no payment decision at all).
- On tasks that reuse the memories' own words, v3 equals v2, except "database migration script" (70% vs 86%). Embeddings still rate the deploy "rollback script" decisions as close (0.30-0.33), and drop some database decisions (e.g. "users table index") below the 0.25 cutoff. So embeddings did not fix the "script" false match from Day 6.
- A hybrid (higher of keyword and embedding score) was tried and dropped: 80% on the database task but only 71% and 75% on two reworded tasks.
- Size, budget and stale memories are unchanged: every v3 brief stays under 1,500 tokens and shows 0 stale memories.
- Caveat: the fake project's memories are templated and start with their area name ("database: ..."), which favours keyword matching. Real repositories in the 8 evaluation scenarios are the fairer test.
- If sentence-transformers or the model is unavailable, `rank` falls back to keyword ranking (v2 behaviour).

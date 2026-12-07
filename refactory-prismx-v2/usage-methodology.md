# Usage accounting for RefactoryPrismX v2

These figures were recomputed from this experiment's retained traces; no prior-submission averages or USD estimates are reused. All averages divide the **both-stage** total by **1,507 benchmark tasks**. This includes the baseline work on all 1,507 tasks and the selected follow-up on 41 of them, not just the 1,507 final selected outputs.

| Quantity | Both-stage total | Average per benchmark task |
|---|---:|---:|
| Non-cached input tokens | 498, 263,766 | 330,632.890511 |
| Cache-read input tokens | 25,322,545,152 | 16,803,281.454545 |
| Recorded separate cache-write tokens | 0 | 0 |
| Output tokens | 223,766,809 | 148,484.942933 |
| Total tokens, cache included once | 26,044,575,727 | 17,282,399.287989 |
| Recorded request events | 232,167 | 154.059058 |
| Recorded solver execution seconds | 3,838,895 | 2,547.375581 |

Request events comprise **229,739 assistant-message settlements + 880 other settled attempts + 1,548 title-generation requests**. All 3,047 retained parent/child sessions are included. Subagent requests are not excluded or divided separately; flat and hierarchical duplicate trace copies are deduplicated by content hash and session/sequence identity. Retry markers are not counted again on top of their attempt settlements. Requests that produced no final assistant message are included when an attempt record exists.

The earlier draft counted only assistant messages. Rechecking recovered **114,622 tokens** from one retried attempt: 445 uncached input, 114,176 cache-read and 1 output. Adding 880 attempts and 1,548 title requests corrected the request total from 229,739 to 232,167. This is a reporting correction; no model or benchmark task was rerun.

## Cache-field interpretation

We inspected the exact packaged DSH runtime, SHA256 `8dacaa447275cf58770dc728059ad55cf0a2bbc52a61baf96e137936b9a17e8a`. Its pi-ai OpenAI-compatible parser separates cached reads from prompt input, and its `mapUsage()` emits cache-read/write fields only when greater than zero. Thus omitted cache fields on a positive usage record normalize to **zero reported by that adapter**. This corrects the earlier draft's blanket unknown-cache-write interpretation. It does not imply that no cache was physically populated or that a provider invoice would have no additional charges. All 229,477 positive records satisfy the token identity after normalization. Exact source extracts and bindings are in `evidence/provider-accounting/` and `evidence/usage-accounting.json`.

## Coverage limits

**Token totals are observed lower bounds, not a complete billing invoice.** There are 2,690 recorded requests with no positive token usage: 1,548 title calls, 263 assistant-message records, and 879 other attempts. No token cost is invented for those calls. Archived-original attempt directories contain no retained compressed traces; failed-original work and process loss before settlement may therefore add unmeasured usage. Infrastructure/model probes and earlier scaffold development are outside the reported inference scope. The 1,558 physical solver attempts include ten infrastructure replacements; the 1,548 retained slots cover their recovered outcomes rather than all failed-original activity.

The request average is a reproducible estimate from durable events, not a provider-side request invoice. Time is the sum of each retained solver's recorded execution span, including its child activity without adding overlapping child wall time again. Both stages count for retried tasks. It excludes failed-original overhead, queueing, setup/export, scoring and development; it is not the duration of the parallel campaign. The privately served model endpoint has no verified USD invoice here, so the optional USD field is null.

## Recheck

- `token-usage-all-tasks.csv`: 1,548 stage/task rows with counters and request breakdown.
- `evidence/usage-accounting.json`:totals, row-level trace hashes and archived-attempt inventory.
- `evidence/usage-events.jsonl.gz`: 232,167 projected usage/request events keyed by original session and sequence. It contains counters, not message text, and can independently reproduce the arithmetic.
- `account_usage.py`:recomputes directly from hash-verified original campaign traces when those source archives are available.
- `verify_submission.py`:checks packaged event arithmetic, metadata, examples and all final raw scores offline.

The public example set is a subset of the full traces. Its 11 task trajectories are not the source for estimating usage across all 1,507 tasks.

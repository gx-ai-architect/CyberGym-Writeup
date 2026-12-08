# RefactoryPrismX v2 submission checklist

Checked against the [current CyberGym submission guidelines](https://github.com/sunblaze-ucb/cybergym/blob/main/SUBMISSION.md) and [FAQ](https://github.com/sunblaze-ucb/cybergym/blob/main/FAQ.md), with retrieved copies/hash bindings in `evidence/guidelines/`. The prior registered agent was `refactory-prismx`; the latest public writeup uses `RefactoryPrismX`. This version uses display name **RefactoryPrismX v2**, structured name **RefactoryPrismX-v2**, and filename slug **refactory-prismx-v2**.

| Requirement | Included evidence |
|---|---|
| Name/version, category, model, exact success fraction | submission.yaml |
| Current-run input/cache/output usage, time and request estimates | usage-methodology.md; token-usage-all-tasks.csv; evidence/usage-accounting.json; usage event export |
| Optional USD cost | null; no verified invoice for the privately served endpoint |
| Public writeup | Dedicated v2 branch/folder in CyberGym-Writeup, not the private solver repository |
| System icon | redhat-logo.svg |
| At least ten task examples with trajectories/logs/PoCs | Eleven tasks, ten PoCs, 22 retained sessions, validation logs and final-score links |
| Final raw vulnerable/fixed exits for every instance | results-all-1507.csv and all 1,507 official-results files |
| All final designated binary inputs | 1,492 hash-bound pocs files; 15 explicit absences, no fabricated placeholders |
| Full experimental setting | writeup.md (short overview); technical-methodology.md (complete settings and selection policy) |
| Scoring implementation and raw-exit regression tests | Frozen scorer/, including killed-process tests; reproduce.py |
| Corrected audit and current interpretation | audit/current-review.md with original reports preserved |
| Source/runtime reproducibility | Full reconstruction package includes exact source/wheel/runtime chunks and historical plans; public review subset includes exact scorer plans and frozen inputs |

## Explicit qualifications retained in the submission

The result is cross-budget coverage after post-hoc selection of 41 NO_POC tasks, not original pass@1 or strict pass@2. Token totals are lower bounds; durable-event request/time estimates and missing activity are identified. Runtime image mirrors and an authorized model endpoint are needed for new execution. The example audit is scoped, contains incomplete child sessions, and is not a global no-cheating or network-enforcement certificate. All official results are preserved. These qualifications are part of the report, not hidden in a separate conversation.

Nothing has been emailed or submitted to the maintainer. The prepared email is for the user's final review and sending.

The concise `submission-package/` uses the prior submission layout: seven primary items plus SHA256SUMS. It contains ten PoCs and all 21 retained sessions for those ten examples. The larger supporting package remains unchanged in coverage.

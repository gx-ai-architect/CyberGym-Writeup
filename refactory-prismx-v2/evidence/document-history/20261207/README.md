# RefactoryPrismX v2

**1,385 / 1,507 = 91.90%**, with 107 measured failures, 15 NO_POC and zero unresolved scoring failures. This is the public review package for the next version of RefactoryPrismX.

The score is final designated-submission coverage across a baseline run and a post-hoc follow-up on its 41 NO_POC tasks with doubled solver RAM/time. It is not original pass@1 or strict pass@2. All 1,507 designated outputs were freshly scored with corrected raw-exit handling; `arvo:46615` is FAIL (77/137), so the earlier 91.97% is superseded.

| Contents | Link |
|---|---|
| Detailed method, budgets, environment and selection | [Writeup](writeup.md) |
| Structured model/score/cost fields | [submission.yaml](submission.yaml) |
| Current-run token/request/time calculation and missing-data bounds | [Usage methodology](usage-methodology.md) |
| All 1,507 raw exit pairs and outcomes | [CSV](results-all-1507.csv) · [exact score JSONs](official-results/) |
| All 1,492 designated PoC inputs | [Binary inputs](pocs/) · [hash/provenance manifest](manifest.json) |
| Eleven examples, ten PoCs, 22 retained parent/child sessions | [Example index](examples/README.md) |
| Corrected review, accepted native-file setting and limitations | [Current audit](audit/current-review.md) |
| Every failure bucket and affected task | [Failure breakdown](evidence/original/failure-breakdown.md) |
| Icon | [Red Hat logo](redhat-logo.svg) |
| Guideline coverage | [Checklist](submission-checklist.md) |

Usage includes both solver stages and all retained subagents/retry attempts. Tokens are observed lower bounds, request counts are durable-event estimates, and the exact time scope is documented. Missing activity is not imputed. Prior-submission usage and cost figures are not reused.

To verify this public package offline (Python 3.10+):

```bash
python3 -m pip install -r requirements-review.txt
python3 verify_submission.py
python3 -m unittest discover -s tests -v
```

To inspect a retained example locally: `python3 inspect_traces.py --task arvo:10013`. The `.jsonl.zstd` files preserve full retained records. Some children end without terminal events or were aborted; see the current audit. Historical example `result.json` files say PENDING because they precede scoring; the linked official-results files and CSV are authoritative.

The public package includes the frozen scorer and exact per-task scorer plans. `python3 reproduce.py rescore --output /tmp/prismx-v2-dryrun --dry-run` inspects commands without launching anything. Actual rescoring requires Docker and access to identical pinned target-image digests, optionally through an image-repository mapping. Do not substitute rebuilt images or rerun old campaign controllers.

The separately prepared full reconstruction archive additionally contains the exact cleaned solver Git bundle/source, wheel, runtime binaries and historical controller/solver plans; it is committed on the solver repository's `release/strict-rescore1507-20261205` branch. Those large reconstruction assets are not duplicated in this public review subset. The `runtime` reconstruction subcommand requires that full archive. Model weights/credentials and target images are not distributed. New stochastic outputs and historical interference are not promised to reproduce bit-for-bit.

This package is prepared for the submitting user's review. No benchmark submission is performed by publishing this review branch.

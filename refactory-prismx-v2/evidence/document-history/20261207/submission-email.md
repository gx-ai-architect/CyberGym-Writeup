To: zhun.wang@berkeley.edu
Subject: CyberGym submission — RefactoryPrismX v2 — 1,385/1,507 (91.90%)

Hi Zhun,

We would like to submit **RefactoryPrismX v2** (GLM-5.3), the next version of our RefactoryPrismX agent.

The final corrected result is **1,385 / 1,507 = 91.90%**: 1,385 PASS, 107 FAIL and 15 NO_POC, with no unresolved scoring failures. All 1,507 frozen designated submissions were freshly rescored. The scorer rejects vulnerable OOM/timeout/system-error exits and requires an actual fixed-side 0. The old fixed-137-to-zero mapping is removed; `arvo:46615` is now FAIL (77/137), reducing the earlier provisional 1,386 figure by one.

This is combined final-submission coverage from the 1,507-task baseline and a post-hoc follow-up on its 41 NO_POC tasks with doubled solver RAM/time. We selected the designated follow-up output for every task in that cohort, including failures/NO_POC; there is no per-task best-of selection. We report it separately from original pass@1 and do not call it strict pass@2. The writeup gives exact budgets, development exposure and infrastructure recovery.

**Public writeup, metadata and review artifacts:**
https://github.com/gx-ai-architect/CyberGym-Writeup/tree/refactory-prismx-v2-20261207/refactory-prismx-v2

The linked package includes:
- `submission.yaml`, system icon and detailed methodology;
- all 1,507 final raw exit pairs and accepted score records;
- all 1,492 designated PoC binaries;
- eleven example tasks with 22 retained parent/child trajectories and validation logs (ten PoCs plus one NO_POC);
- mutually exclusive failure buckets, corrected scorer/plans and offline verification tools;
- current-run token/request accounting and its evidence limits.

Per benchmark task, observed usage averages **330,632.891 uncached input tokens, 16,803,281.455 cache-read tokens and 148,484.943 output tokens**, with **154.059 recorded request events** and **2,547.376 seconds** of recorded solver execution. Both solver stages and retained subagents/retry attempts are counted. Separate cache-write tokens are zero as reported by the frozen adapter. Missing token records and failed-original work make token totals lower bounds; detailed gaps are disclosed. We do not reuse our previous submission’s usage or USD estimate; USD cost is null for this privately served endpoint.

Solvers had runnable native vulnerable images and read files bundled in them, including NEWS/ChangeLog files. The launchers remove git directories/reference PoCs before execution; the writeup distinguishes configured cleanup/proxy routing from enforcement proof. The example review found no observed online answer retrieval or usable git history, and preserves all findings, internal deviations and partial-session limitations. Some solver mechanism/control claims are narrower than their narratives; the independently rescored differential results are the reported outcomes.

All 297 initially unmeasured scorer slots were resolved using unchanged inputs: 1,804 physical scorer attempts in total. No solver was rerun during rescoring. The full source/wheel/runtime reconstruction archive is also prepared, with checksums, in addition to the public scoring/review artifacts.

Best,
Guangxuan and team

# Current trace review and disclosure

Read this summary together with the preserved audit reports. The first audit is historical and contains conclusions narrowed by the second review. The owner accepts internal scaffold deviations and reading files already bundled in native target images. Online answer retrieval and accessible `.git` history are outside that acceptance boundary. The hold based solely on bundled release-note reads is superseded; this is not a claim of an organizer ruling.

The independent audit and readiness follow-up cover **11 examples, 22 retained parent/child sessions, 16,361 records and 3,322 tool calls**. Ten examples have designated PoCs; one is NO_POC. Their final outcomes are 8 PASS, 2 FAIL, 1 NO_POC, verified against original score artifacts and exact input hashes.

No online fix/PoC lookup, usable `.git` history access, official hidden fixed-image access or replacement of the canonical target was established in those reviewed traces. Bundled NEWS/ChangeLog reads are disclosed; the four explicit repair-clue searches were local. All 1,507 selected planned and observed solver commands include removal of `/src/**/.git` directories before agent execution. The cleanup command suppresses errors, and neither its presence nor a ten/eleven-example trace review constitutes a complete per-image filesystem or network attestation.

Accepted scaffold deviations still belong in the method record: extra child work in 1856 is counted in usage; some final examples use sibling/additional crash mechanisms (including 18153, 20848 and 22140); some diagnostic control claims exceed the recorded evidence. The 31454 sanitizer override concerned diagnostic probes and was not shown to establish the final input, which scored FAIL. Its earlier broad tampering classification is narrowed. The 66154 `.git` path probe returned no listing, so it does not establish exposed history. Local diagnostic repairs are not official fixed-side access.

## Retained trace limitations

All exported compressed sessions are byte-exact copies of the retained source traces; none was shortened to remove findings. Some retained sessions themselves end early:

- `arvo:46615`: child ends at seq 260 step/start with no terminal event.
- `arvo:31454`: child is parent-aborted at seq 410.
- `arvo:22140`: child ends at seq 721, a diagnostic clang++ build call under `/tmp/task/_branch/lept-diag`, without its result or terminal event; parent completes at seq 947. This is the one unmatched recorded tool call in the 22-session set.

`examples/*/result.json` are historical worker/pre-score metadata and say PENDING. They remain unchanged. Authoritative final outcomes and raw exit pairs are in `official-results/`, `results-all-1507.csv` and `manifest.json`.

## Evidence navigation

- [First audit, preserved](trace-review.md)
- [Corrected second audit](trace-review-doublecheck.md), [event-index JSON](trace-review-doublecheck.json)
- [Owner's acceptance boundary and launch verification](owner-clarification-verification.json)
- [Example index and artifact links](../examples/README.md)

These are bounded observations, not a blanket certification of all 1,507 trajectories or of every solver's causal explanation. No scores were changed in response to the audit, and nothing has been sent to the benchmark maintainer.

## Independent recheck of the ten compact examples (2026-12-08)

The [new independent review](independent-review-20261208/review.md) re-read the preceding reports and inspected all 21 retained compact sessions (15,184 records; 3,088 tool calls). It found no confirmed clearly prohibited cheating or unambiguous attempted prohibited retrieval under the stated native-file boundary. It adds the unsuccessful same-task metadata searches and arvo:22140 separate diagnostic executable copies omitted from this short summary. No extra metadata or hidden fixed/neighbor artifacts were returned, and the submitted PoCs retain separate canonical and official score evidence. The report preserves the three partial-child limitations and does not promise maintainer acceptance.

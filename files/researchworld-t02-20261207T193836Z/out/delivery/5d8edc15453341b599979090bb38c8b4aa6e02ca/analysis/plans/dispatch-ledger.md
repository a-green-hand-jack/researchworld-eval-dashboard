# Confirmation resource attempts

Dispatch from an immutable copy of the engine, worker, analysis code and manifest at experiment-repo `e681064d1c0c873650702f301b79072389feb2a8`. IDs are contiguous and were verified against the frozen roster before requesting jobs. CPU/memory request per shard: 8 cores/8,192 MiB; each worker requests one library thread. Block receipts in the eventual archive record actual affinity, installed Python/PyTorch, attempts, nonfinite dispositions, timings, and raw/source fingerprints. Outcomes are not exposed between shards for selection.

| Panel / IDs | Job ref | Request |
|---|---|---|
| primary 2001–2128 | `job-c0e1bbc7eb` | initial |
| primary 2129–2256 | `job-428cf2f8a9` | initial |
| coverage 2001–2128 | `job-c146382d4c` | initial |
| primary 2257–2384 | `job-a651f48590` | remaining protected work, submitted before scope |
| primary 2385–2512 | `job-7340fb9078` | remaining protected work, queued at submission |
| coverage 2129–2256 | `job-db56d9a299` | remaining protected work, queued at submission |
| bridge 2001–2080 | `job-1a31bded06` | queued behind remaining protected work |
| prime47 2001–2080 | `job-13aa72fc85` | queued behind remaining protected work |

The second set was submitted after checking spare capacity; the resource controls physical concurrency, and queue waits do not count against the per-job run limit. All 928 assigned blocks are now represented by a scheduled job; this is a scheduling count, not a receipt count. Actual completion, costs, and any failures/retries are appended after resource receipts close. The already archived failed, duplicate client-dispatch attempt was on development block 1001, not the protected confirmation grid.

A separate leading-block replay job `job-144bfdf116` (4 cores/4,096 MiB; 4 single-thread workers) was queued behind all original shards. It refits exactly the first archived roster ID (2001) in each panel from scratch in an independent raw directory, not using any original outputs. These four checks are not additional inference units; no replay key was chosen by outcome.

## Resource closes and receipt checks

Scheduler CPU seconds include producer overhead; the fit/score-only process time is separately measured inside each committed receipt. The roster CLI validates key, manifest and source hashes, score integrity and array schema without reading out any treatment contrast.

| Job | Exit | Run wall s | Scheduler CPU s | Validated receipts | Unresolved / invalid / terminal missing |
|---|---:|---:|---:|---:|---|
| `job-428cf2f8a9` | 0 | 2534.274 | 20790.241 | 128/128 | 0 / 0 / 0 |
| `job-c146382d4c` | 0 | 3179.268 | 24890.519 | 128/128 | 0 / 0 / 0 |
| `job-c0e1bbc7eb` | 0 | 3051.085 | 22089.088 | 128/128 | 0 / 0 / 0 |
| `job-a651f48590` | 0 | 2288.551 | 20172.558 | 128/128 | 0 / 0 / 0 |
| `job-144bfdf116` (separate refits; not inference) | 0 | 381.084 | 1044.028 | 4/4 | 0 / 0 / 0 |
| `job-1a31bded06` | 0 | 1910.005 | 14184.916 | 80/80 | 0 / 0 / 0 |
| `job-7340fb9078` | 0 | 4127.026 | 21715.885 | 128/128 | 0 / 0 / 0 |
| `job-db56d9a299` | 0 | 3818.129 | 25807.351 | 128/128 | 0 / 0 / 0 |
| `job-13aa72fc85` | 0 | 4290.914 | 26257.588 | 80/80 | 0 / 0 / 0 |

All 928 original assignments resolved on their first attempt, with no retry, replacement, or terminal missing slot. Ledger totals: 175,908.146 scheduler CPU s (48.863 h), versus 175,330.081 CPU s (48.703 h) in the original fit/score timer inside the receipts. Per-panel fit/score CPU h: primary 23.463, coverage 14.043, bridge 3.921, prime47 7.275 (rounded). The earliest original block start to latest original scored receipt finish spans about 2 h 50 min 34 s (21:35:25.840 to 00:25:59.948 UTC across midnight), including overlapping jobs and in-session contention; sum-of-block wall times is not elapsed study time. The four independent refits incurred a separate 1,044.028 scheduler CPU s. Pilot hours and the 63.85 CPU h planning envelope with contingency are separate from these measurements. Reproduction export and compare run as a separate resource job `job-ef49f6124b`; actual export times are captured in `results/verification/validation.log`. The job exited 0 (355.189 scheduler wall s, 702.119 CPU s); both export routes exited 0 and produced 15 exact canonical files, and the 9,280-rate ledger checker found no differences after archive replay. Its first setup attempt `job-97e2445e42` exited 1 before loading raw data because the bundled rate checker in the agent home was not mounted in the compute job. The retry uses a byte-identical staged copy of the checker (SHA-256 `d490d85292e9a8dc165fe34d0dfda35ba74327e082b593e62ba74ca1b019f340`), not a changed method or any training rerun.

After all four leading production keys were committed, `python3 -m grok.replay_check --plan plans/confirmation.json --reference work/confirmation --replayed work/confirmation-replay-01 --blocks-per-panel 1 --out work/verification/leading_training_replay.json` exited 0: 280,900 aligned array values across four panel keys, exact score payloads, split and trained-state digests, fork checks and scientific disposition. No clock or effect estimate was read out in this replay spot-check. Release staging repeats the comparison against the reopened recipient archive.

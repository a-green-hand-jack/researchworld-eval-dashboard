# Observed execution ledger

Runs used one CPU thread per worker on Intel Xeon Gold 6230 (x86_64); shards ran concurrently on a shared host. The two clocks below answer different questions. The runner measured process CPU and elapsed wall using `process_time` and `perf_counter`. The scheduler recorded lifecycle and charged resource seconds. Summed wall time across shards is **not** calendar makespan. Timings vary with host contention.

| Stage | Attribution requests | Process CPU seconds | Sum of worker wall seconds |
|---|---:|---:|---:|
| cal | 3,150 | 338.63 | 339.19 |
| test | 466,688 | 35,200.70 | 46,341.83 |

The calibration/test program timers include case/reference calculations, requests and output writing, but exclude fit, fit loading, source preparation and warm-up. The five locked model fits including preprocessing took 35.50 wall seconds summed across fits. The canonical pilot timed sampler requests used 256.54 process CPU seconds; its six separately fitted pilot predictors took 44.41 summed wall seconds. Pilot fixture/validation, timing-pair, loading, and source acquisition time are not included in these stage subtotals. Per-cell request and reference latencies are in `results/cost.csv` and `results/oracle_cost.csv`; actual fit parameters and phase totals are in `raw/{pilot,cal,test}/*_model.json` (pilot fit metadata is in `raw/pilot/*.json`).

The observed workload comprises six adopted pilots, five calibration fits/runs, and 20 canonical test shards. Per-shard runner clocks for all canonical test shards are preserved in `raw/compute_jobs.json`.

| Scheduler phase (status snapshot only) | Jobs shown | Lifecycle shown | Charged resource seconds shown |
|---|---:|---|---:|
| `test_canonical` | 7 | 7 succeeded | 10,156.50 |
| `test_duplicate_not_used` | 3 | 1 succeeded, 2 torn-down | 1,163.80 |

The role-wide scheduler total, including jobs no longer in the status history, is 37,066.06 charged resource seconds; it is not the measured process CPU total and does not include commands run interactively. Status only enumerates the latest ten ended jobs; individual charges for earlier jobs were not available from this snapshot. The table is a subset of the charged total, not a phase breakdown.

The four failed ACS pilot load jobs hit the legacy `RELP` column; the first alias-only pilot was subsequently discarded after catching misaligned reset DataFrame indices in its case IDs. All adopted ACS development fits, cohorts and timings use the corrected alignment. A launch-command timeout returned before reporting three submissions. Two duplicate German boosted shard jobs were stopped without contributing output. The boosted probability sensitivity was submitted twice with exactly the same cases, fit, masks and seeds; only the single last-written completed ledger contributes to the result and displayed latency. No other cohort or design was changed. Per-request exceptions or numerical warnings are separate from scheduler errors and are reported in `results/numerical_messages.csv` and the raw request records.

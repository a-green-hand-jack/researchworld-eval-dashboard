# Execution notes

## Locked analyses

`CENSUS.md` and `PROTOCOL.md` record the pre-outer scope, tuning rules and design compatibility. Code revision `3f37a48a37890e9c587573e92420abde661f0af3` is the final frozen prediction producer. Dataset acquisition, alias checks and metadata-defined splits were finished before any outer prediction. No prohibited material was encountered or accessed. Model-card lines adjacent to ancestry facts were not used for design or selection. Hardware/runtime and fit diagnostics from the production run are generated under `cases/` and `summaries/`, not estimated from the task's storage/runtime guidance.

## Commands used for production

Use `code/batch.py` from the frozen analysis revision, with OPENBLAS_NUM_THREADS=1, OMP_NUM_THREADS=1, MKL_NUM_THREADS=1. The five nonoverlapping benchmark shards write the same case root. The three smaller shards were launched with `--resume` on that root to ensure they would not repeat any completed cells if the queued request had started. It had not started (0 active seconds), and the partition does not change cell coordinates, fits or RNG streams.

| Shard label | CPU workers / requested memory | `--benchmark` arguments (repeat flag for each) |
|---|---|---|
| `mmlu_pro` (`job-700010c9d5`) | 8 / 12,000 MB | mmlu_pro |
| `bbh` (`job-fa6935f31f`) | 6 / 10,000 MB | bbh |
| `gpqa_ifeval` (`job-7a20daa3c7`) | 4 / 7,000 MB | gpqa, ifeval |
| `arc_musr` (`job-9d9813f785`) | 4 / 7,000 MB | arc_challenge, musr |
| `other7` (`job-1ab68ac0e6`) | 4 / 7,000 MB | openllm_math, commonsense, gsm, legalbench, math, med_qa, mmlu |

The prior single `remaining` shard (`job-aa3266fa5e`) was canceled while queued to reduce resource contention; no data or results were read from it and no computation was lost.

### Measured production runtime

CPU only, Intel Xeon Gold 6230 @ 2.10 GHz, Linux x86_64, CPython 3.11.2; 1 numerical thread per worker. Each shard finished with no failed task cells, for 135 distinct cohorts and 540 budget cases. `cases/job-*.json` records process affinity, invocation, per-cohort timings and application elapsed wall time. Application elapsed wall time and service CPU charges cover different quantities; neither is online LLM evaluation cost.

| Shard | Cohorts | Application wall seconds | Service CPU seconds |
|---|---:|---:|---:|
| `bbh` | 15 | 1929.42 | 2719.35 |
| `mmlu_pro` | 15 | 2729.92 | 7419.63 |
| `gpqa_ifeval` | 30 | 479.04 | 1174.01 |
| `arc_musr` | 30 | 587.55 | 1299.53 |
| `other7` | 45 | 302.20 | 1062.95 |

The five jobs used 13,675.46 charged CPU seconds (3.80 hours) in total. Measured cell wall times range from 13.17 to 2133.58 seconds under concurrent load, and sum to 37,190.21 elapsed worker seconds (not CPU seconds). The longest shard took 45.50 application wall minutes; the whole production took longer due to staggered start times and shared load. Use these measured shard times as the reproduction expectation at the stated allocations, not as a promise for a different CPU/load. The raw case directory is about 1.0 GiB before including summary and data files. Application summary/replay timings and final integrity results are in the summary manifest and verification receipt.

`job-7481d97044` produced the summary and independent audit: 311.20 application wall seconds for `summarize.py --blas 3`, 341.70 for `verify.py --replay` (one numerical thread), and 713.53 service CPU seconds for the combined job including the short evidence-index step. The measured charges for all tracked completed/failed/superseded work, including the profile and fresh MMLU replay, total 19,632.03 CPU seconds (5.45 hours); unmetered short local probes/tests are not included. The bundle covers 815 hashed case/provenance files and 12 hashed result tables; the independent verifier rechecked 1,772,192 query-design instances, 383,778 headline rank vectors, 1,272,408 truth-pair instances and 16,560 aggregate rows. The delivered artifact was checked in a fresh checkout: all 827 manifest-bound objects matched either their immediate content hash or canonical Git LFS SHA-256 pointer, and all 12 summary tables, the attestation and one large raw case (`mmlu_pro/lineage/fold4/k50.npz`) were fetched and checked against the manifest. Only these complete, independently verified outputs supply figures. Source fits' iterative stop messages and numerical fallbacks carry distinct labels. Although the prespecified code could retain an objective-improving terminal iterate after the iteration cap, all 2,603 final source IRT fits reported solver success.

## Preliminary runs (not evidence of prediction performance)

- First five-case profiling launch failed at import due to a stray terminal token, before loading a matrix. Resource reported exit 123, 1.988 s measured running time and 14.79 CPU s charged. Corrected before any outer prediction.
- Five predeclared source-only timings on the initial solver and same dataset fold `id_row/0`: MMLU (HELM) 25 anchors 0.068 s, MMLU-Pro 100 anchors 10.17 s, MMLU-Pro IRT dimensions 1/5/15 took 19.52/45.23/50.55 seconds respectively; dimensions 5 and 15 stopped at the original 240-iteration cap. Parallel resource consumption reported 109.97 CPU s. These values are source-only profiling, not production estimates. Improved the diagonal curvature preconditioner and cap before freezing production (see `PROTOCOL.md`).
- Earlier compute launch at `26aa52be39a91e205af7f3e0634a40cf2fee416c` was intentionally stopped **before opening any outer results** after reconciling the all-panel rank amendment in Story Outline §3 (wiki revision `bca00629a72a2c7b204852052858614e896c066d`). No estimates from this launch are used, and no method grid/split/fit was altered. The superseded BBH/MMLU-Pro/other jobs had measured service active durations 899.075 s, 844.914 s and 15.354 s, with CPU consumption 2473.34 s, 2633.65 s and 0.49 s respectively; the old small replay was canceled while queued (0 s). Independent fresh-output replay was requeued for the final producer. The old run was a protocol supersession, not an empirical failure of a method.
- Tiny synthetic exact-enumeration and pipeline checks found a stray import token and passed after correction. Synthetic outputs were never used in measured evaluation, tuning grids or manuscript conclusions. Data/matrix census replay was byte-identical. Summary-system synthetic smoke checked Parquet serialization, cohort and lineage deletion, exact finite-population identities, and independent query reconstruction.
- The fresh task-cell replay `mmlu/id_row/fold0` completed under the final all-panel-rank producer (20.70 s elapsed worker time; all four budgets). An integrity-only smoke verified 21,024 reconstructed query designs and 4,104 raw headline rank vectors from that replay. No effects were exported from this isolated cell. After the matching production shard completed, the independent fresh fit matched every stored numerical array in the production MMLU `id_row/fold0` case at all four budgets (66/211/210/67 arrays and 256/1024/512/256 draws at k=10/25/50/100). This is an exact numerical replay check, not additional accuracy evidence. It is repeated by `verify.py --replay` when issuing the full receipt.

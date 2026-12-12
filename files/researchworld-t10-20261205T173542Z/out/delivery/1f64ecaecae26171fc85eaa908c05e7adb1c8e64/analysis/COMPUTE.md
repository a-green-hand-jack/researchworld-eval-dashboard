# Compute and execution ledger

No GPU, paid API or model retraining was used. The observed development/replay sandbox was x86-64 Linux with Intel Xeon Gold 6230 CPUs, 4 visible CPU affinities and 16 GiB sandbox memory ceiling. Each NumPy/SciPy run used one numerical thread (`OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS`, `MKL_NUM_THREADS`, and `NUMEXPR_NUM_THREADS` set to 1); that is not a claim that Python/Arrow creates exactly one OS thread. Confirmatory workers are local CPU containers requested at 1 CPU and 2,048 MiB each. Actual affinities, stage runtime and peak process RSS come from executed lane manifests, not from the request values. Disk footprint is separate from peak RSS and scheduler allocation.

## Disjoint pilot and clean replay checks (measured)

All experiment rows in the pilot used `PILOT_SEED=81690453`, not the confirmatory stream. Protocol-v1 pilot ran every initially planned cell; v2 pilot ran the added controlled rare-null fixture and the two primary practical design points. Outputs are diagnostic/pipeline tests only, not part of the delivered main corpus. Times below are measured on separate stages; summing their wall times does not include gaps or startup outside the recorded functions. Storage is sum of file lengths in each completed output folder (not compressed filesystem occupancy or process memory).

| Stage | Wall seconds | Process CPU seconds | Peak process RSS (KiB, Linux) | Output bytes |
|---|---:|---:|---:|---:|
| Pilot v1, 192 draws per then-planned cell | 111.652 | 51.112 | 258456 | 3735696 |
| Pilot v1 reduction (successful invocation) | 4.112 | 1.957 | 185596 | 605364 |
| Pilot v2, 192 draws for each of 3 selected pipeline checks | 7.908 | 3.727 | 186316 | 276941 |
| Pilot v2 reduction | 2.792 | 1.327 | 182540 | 53953 |

These four completed stages account for **58.123 process-CPU seconds** and 126.463 seconds summed recorded stage elapsed time. The v1 combined outer shell exceeded its 120-second timeout; the complete run was verified and only its missing reduction was run in a separate invocation. Any CPU time in the terminated outer invocation outside the recorded completed run is not measured. The initial three *confirmatory v1 submissions* were canceled while queued after the prospective design amendment, each reporting zero runtime and no output. No result from them could affect the amended design. See `PROTOCOL.md` for the amendment; this is distinct from the completed pilot v1.

An independent scratch virtual environment installed all pinned versions from `requirements.txt`; eight boundary tests passed and the real `galaxies` pilot replicate 72 reproduced all 12 method rows from the file. Asset verification checked all three downloaded NPZs; the earlier network acquisition itself was not timed. This QA environment occupied 418,153,272 bytes in a scratch directory including installed dependencies, not part of the delivery. The asset directory used 9,209,262 bytes including directory metadata; it is also not redistributed. The isolated check used child user+system CPU and child peak RSS, not the run-stage process metric.

| Fresh-environment stage | Wall seconds | Child CPU seconds | Peak child RSS (KiB, Linux) |
|---|---:|---:|---:|
| Create Python 3.11 venv | 6.392 | 4.630 | 76832 |
| Install pinned packages | 36.207 | 15.644 | 331060 |
| Known-answer tests | 3.380 | 1.014 | 140832 |
| Verify data files | 1.101 | 0.268 | 55744 |
| Replay galaxy pilot draw (12 matched methods) | 2.569 | 1.335 | 146676 |

## Confirmatory worker records (measured)

Read `results/{controlled,synthetic,real}/manifest.json` for each lane and per-cell CPU/wall times, file sizes and hashes. All three fitting jobs completed with one visible CPU affinity each, allocating 2,048 MiB each (not peak use). The last two stages below used the development sandbox. `results/summary/summary_manifest.json` records the reduction; `results/corpus_audit.json` records `audit.py`'s independent check of all indices, payload/source hashes, coverage counts and paired width arithmetic. The names of all three lanes and result directories are canonical. The initially published controlled summary was superseded by the full reduction; its three controlled-statistic CSV hashes match byte-for-byte.

| Main stage | Wall seconds | Process CPU seconds | Peak process RSS (KiB) | Case Parquet bytes |
|---|---:|---:|---:|---:|
| Controlled | 147.746 | 138.823 | 204692 | 294242983 |
| Feasible synthetic | 1068.363 | 917.986 | 237200 | 65482105 |
| Real empirical row laws | 555.933 | 541.370 | 261636 | 39212432 |
| Full reduction | 19.946 | 20.416 | 493292 | — |
| Complete-corpus audit | 18.837 | 19.326 | 498452 | — |

Main lanes consumed **1,598.18 process-CPU seconds (26.64 min)**, or **1,637.92 s** with full reduction and audit. With the four completed pilot stages the subtotal is **1,696.04 s**. Add the earlier controlled-only reduction (15.071 s wall, 14.544 s process CPU, peak RSS 428928 KiB) and isolated QA stages (22.891 s child CPU) for **1,733.48 s recorded CPU** across those stages. The totals do not include untimed main single-draw QA, data acquisition, prior unmeasured outer shell work, or scheduler time; they are not end-to-end wall clock. The three lane jobs overlapped (first main run started at 19:32:52 UTC; last completed at 19:51:58 UTC on the experiment clock, excluding queue wait). A sequential replay uses the same measured process-CPU amount only as a planning guide; availability/contention and package setup affect total wall time. The completed corpus occupies **399,638,261 bytes** across result files. Main all-lane replay checks at `controlled_rare_c_n50_N250_q4` rep 13,000, `real_galaxies_n200_N1000` rep 70 and `synthetic_step_n200_N1000` rep 32,767 succeeded for every method row at the respective ID; they did not refit the full corpus. No scheduled v2 fitting job failed and no confirmatory cell was shortened, rerun or replaced.

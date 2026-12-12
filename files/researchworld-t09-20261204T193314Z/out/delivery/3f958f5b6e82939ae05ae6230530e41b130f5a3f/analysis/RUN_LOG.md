# CPU execution record

All outcomes and randomized assignments are synthetic. Runtime was measured on a shared Linux x86_64 host with Intel Xeon Gold 6230 CPUs (2.10 GHz), no GPU, and one BLAS/OpenMP thread per simulation worker. The allocation columns denote requested resources, not measured peak usage. Driver elapsed time includes subprocess startup and output writes, but not waiting in the scheduler. Jobs overlapped, so the sum is stage time, not wall-clock project turnaround.

| Stage | Allocation / workers | Observed driver time | Completed scope |
|---|---:|---:|---|
| `gate.run topology` | 8 CPU, 6,000 MB / 8 | 25.95 s | all 20 fixed topologies (including linked), exact HT risk |
| `gate.run pilot` | 16 CPU, 12,000 MB / 16 | 289.04 s | 19 graph blocks, 200 draws per design |
| `gate.run primary --plan primary_plan.json` | 20 CPU, 18,000 MB / 20 | 2,123.56 s | all 352 shards, 19 graph blocks, no rerandomized or discarded draws |
| `gate.run bump` | 3 CPU, 3,200 MB / 3 | 25.47 s | 12 shards, 3,000 sign pairs per design |
| `gate.summarize --work ... --output .../summary` | 4 CPU, 7,000 MB | 38.161 s | all 19 accuracy graphs, linked test, 1,999 resamples |
| `gate.archive --work ... --output .../raw` | same 4 CPU / 7,000 MB job | 29.641 s | 97 raw data files, 1,454,698 rows including topology metadata |
| `gate.verify --raw .../raw --summary .../summary --output .../validation.json` | same job | 14.341 s | integrity and summary reproduction passed |

The four simulation/data drivers used `--snap /hutian/facebook_combined.txt.gz --out /hutian/gate-work` at run time. The SNAP file matched the pinned SHA-256. The four simulation/data stages sum to 2,464.02 elapsed stage seconds, and the seven stages sum to 2,546.16 s (42.4 min; not CPU-hours); run time on a different number of workers or host is not measured here. The packed raw data occupy 158,052,761 bytes (150.7 MiB); intermediate shard storage also includes the LFS-independent build copies. `results/validation.json` is the successful offline audit output. See `REPRODUCE.md` for equivalent relative paths and pinned versions.

Eight unit checks pass, including numerical bias-kernel integration, SVD rank conditions, exact assignment/offset enumeration on a tiny graph, and different own- versus joint-success denominators. Smoke runs used 3 SNAP pilot-seed draws and 10 linked draws before expansion; these smoke files were not used as extra repetitions. One pre-freeze invocation of `gate.plan` stopped on a pandas `.T` column-name collision; the parser was fixed and rerun on the unchanged independent pilot. The size-grid correction (1,024 to 2,048) was made before pilot simulation because expected within-block degree 51.2 could not fit in size-32 blocks. Controlled-only summary checks while the stress cases ran were not used to choose settings or counts. No primary simulation shard failed or was rerun. Unavailable individual fits and zero-exposure assignments remain in the completed data.

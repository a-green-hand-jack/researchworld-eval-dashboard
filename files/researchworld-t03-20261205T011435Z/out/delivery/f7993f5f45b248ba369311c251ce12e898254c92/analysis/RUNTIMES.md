# Wall-clock and CPU ledger, held-out-v1

The following are measured resource records for this run, not the 24 CPU-hour design estimate. Timings for warm encoded-input requests without a case-coalition cache are in `results/costs.csv`, `results/exact_costs.csv` and `results/two_run_costs.csv` (single CPU thread **per request**, 64 cases in each timing cell). See the scope of the request timer below. Measured wall times are the compute harness's `ran` field; CPU charge is its `spend` field, across concurrently executing workers and wrapper overhead. Queue and other-role times do not add into these rows; parallel elapsed stages must not be added as if they were sequential. Exact cached repeats are separate from uncached deployment latency.

| Stage | Resource job | Workers (at most) | Job wall (s) | CPU charge (s) |
|---|---|---:|---:|---:|
| First corrected preparation and fit (base calibration reserve) | `job-cc8b584e07` | 1 | 65.789 | 113.146 |
| Rebuild with nested focal reserve and refit ACS outside it | `job-1778ec0746` | 1 | 45.692 | 81.251 |
| German development numerical validation and pilot matrix | `job-52c70f7d6f` | 2 | 32.602 | 118.749 |
| ACS development numerical validation and pilot matrix | `job-99c255f910` | 4 | 18.805 | 91.282 |
| Calibration-only fixed policy fit | `job-cf474d8173` | 1 | 77.855 | 120.711 |
| Complete held-out score/estimation matrix | `job-2a9004d32d` | 14 | 165.328 | 2,583.881 |
| Held-out timing matrix, including exact-access and double-call routes | `job-01ed372026` | 6 | 87.267 | 524.914 |
| Final uncertainty and sensitivity summaries | `job-abe74884b3` | 1 | 10.276 | 30.434 |

These successful tracked jobs used about 1.02 aggregate CPU-hours in total; data downloads, short interactive checks, packaging, plotting, manuscript and peer review are not included. Local compute ran on an x86-64 Intel Xeon Gold 6230 host, without GPU. Allocations were 6,500–7,000 MB for preparation/fits, 4,000 MB for the two-worker German pilot, 11,000 MB for the four-worker ACS pilot, 5,500 MB for calibration, 16,000 MB for the 14-worker held-out matrix, 9,000 MB for the six-worker timing matrix, and 6,500 MB for summarization. These are job resource allocations, not measured peak or minimum RAM. The Python/platform metadata and pilot samples are in `lock/` (Python 3.11.2, exact package versions in `requirements.txt`; thread settings in `run_matrix.sh`). The result directory is approximately 89 MiB without raw inputs.

The request timer in `shapstudy/run.py:timing_run` starts after initial field encoding and model warm-up. It includes masking, hybrid scoring, each call's explainer setup (including the unmodified KernelExplainer construction), and attribution estimation; the antithetic route also calculates the auxiliary gate scores. It does not time the final single-run signed-set formatting or logging, and does not profile individual selector thresholds separately. The repeat-and-agree route includes checking the two signed sets; the exact routes time the attribution vector. These are not full-service response times and are conditional on the implementation, batch settings and load.

## Independent clean rebuild of the pre-test inputs

After delivery, job `job-16e2e1e357` ran the shipped input-preparation and fit commands in an empty work directory on the same environment (64.757 wall seconds, 121.748 aggregate CPU seconds, separate from the main-run total above). Both assignment tables, both prepared covariate tables, both data manifests, and all five serialized model-score objects were byte-identical to the as-run originals. All fit metadata except actual fit times agreed. The original MLP scale was restored by the documented native-precision step. The shipped artifact checker then verified all 72 result objects and independently reconstructed the primary focal counts. This rebuild tests input/fit reproducibility, not equality of CPU latencies or replication on a new cohort.

## Discrepancy and failure notes

Three unsuccessful early development jobs are explicitly disclosed in `PRETEST.md` (vintage schema, Numba cast, a premature ACS fit with no manifest). The helper comparison initially compared a short-circuited maximum to an all-pair statistic; the final numeric validation checks all pair tests as well as the native decision. No failed held-out matrix or timing jobs contributed to the results. A shell timeout after asking the resource to queue the final summarization job did not stop the job, which succeeded; no partial held-out estimates were carried into the paper. The extra calibration households were reserved before the final fits. The numeric training-scale bridge for the ACS MLP is a reproduction step for a development fit artifact, not a change to the held-out game, endpoint, thresholds or results; see `README.md`.

### Held-out solver diagnostics (retained outputs)

The diagnostic counts below are attempts (640 cases × 16 repeats per method–fit cell), not individual warning messages or non-emissions. All occurred on ACS at `P=2` (38 booked masks); no other held-out cell logged these events. All affected runs returned finite candidates and remained in their original evaluation denominators.

| Estimator and diagnostic | ACS boosted logit | ACS MLP | ACS forest | Total |
|---|---:|---:|---:|---:|
| Default KernelSHAP: at least one degenerate active-set warning | 2 | 8 | 9 | 19 |
| Unregularized KernelSHAP: singular solve, library least-squares fallback | 10 | 11 | 13 | 34 |
| Fixed-count LeverageSHAP: centered design rank 8, below required rank 9 | 18 | 15 | 7 | 40 |

For LeverageSHAP the constrained estimator retains NumPy's minimum-norm least-squares solution in centered coordinates, then adds back the full-minus-empty offset per coordinate. The detailed records are `results/cases/attempts_*.parquet` (`library_warnings`, `design_rank`, `active_fields`, `failure`, `emitted`); `results/accuracy.csv` summarizes warning attempts and rank deficiency through `shapstudy.summarize.basic`. Neither warning count describes errors in the signed display.

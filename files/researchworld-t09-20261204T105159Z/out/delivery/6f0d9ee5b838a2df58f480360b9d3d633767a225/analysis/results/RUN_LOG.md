# Recorded run and data checks

The data and summaries in this directory are from completed runs, not the earlier smoke tests. Main compute was CPU-only on shared x86-64 containers (CPython 3.11.2 and the pinned stack in `../requirements.lock`).

| Stage | CPU slots requested | Memory requested (`--memory`, MB) | Wall seconds | CPU seconds (resource accounting) | Outcome |
|---|---:|---:|---:|---:|---|
| Independent pilot simulation | 10 | 8,192 | 20.609 | 161.134 | completed |
| Fresh primary simulation | 16 | 20,000 | 345.672 | 2654.048 | completed |
| Paired-bootstrap summaries and dataset assertions | 10 | 18,000 | 3.873 | 8.301 | completed |

Memory values are verified job requests, not required minima or measured peaks. The resource logs for the completed jobs do not include peak memory. These timings exclude dependency installation and input download and depend on host sharing. The pilot planner takes seconds on the same machine. A rough four-worker budget is 10–25 minutes; this is an estimate, not a four-core measurement. Per-graph elapsed times are in the phase manifests, not additive wall times.

- 20 topologies, 60 fixed topology/design pairs; pilot = 12,000 realized assignment rows and 46,200 response rows. Primary = 289,197 realized assignment rows and 1,133,394 response rows. There are 5,000 fresh draws per design on each of the 19 main graphs and 1,399 per design for the linked sign-pair test. The two signs share the same assignment row; responses share it similarly. Reproduce these counts by summing the `*.geometry.parquet` and `*.outcomes.parquet` row counts in `pilot/` and `draws/`. All topology/design metadata and hashes were identical across phases.
- Every main graph reached the prespecified 5,000 cap for at least one pilot-planned metric (often SNIPE paired squared error); achieved intervals, not planning targets, determine comparisons. No pilot geometry satisfied the predeclared additional-curvature rule; all primary witness cells use `M=4`, with a separate full outcome-free sensitivity grid. No primary fit was rerun to narrow an interval or to force a crossing.
- The small-case test suite independently checks the weight/kernel identities, rank-deficient estimability, sign-posterior integral, exact tiny-graph enumeration of exposure/SNIPE estimators and HT risk, hidden-bump equality, the booster split/extrapolation rule, and matched versus separate success denominators. The primary summarization separately asserts noiseless affine bias near zero and the exact opposite-sign quadratic bias identity for every successful assignment, and equality of observed data and fits on the linked-clique support events. It checks the known-model curvature cap on the affine, quadratic, cubic, and flat scenarios.
- See `../README.md` for the pre-primary smoke/summarization errors fixed and design departures. The primary simulation and primary summarization both exited successfully.
- After primary, we added the response eligibility join `ht_reference.csv` and unit tests for that join, exact-size shuffling/SBM probability validation, and the complete-graph rank check. The primary draws were not rerun. The existing summary outputs were checked for exact equality apart from HT tail-description labels, and all ten tests passed.

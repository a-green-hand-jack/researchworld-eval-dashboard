# Reproduction environment and resources

## Executed versus installable environment

`results/summary/compute.json` is the unchanged measured record for the primary run (Linux x86-64, Python 3.11.2, Intel Xeon Gold 6230 CPU, one numerical thread per worker, no GPU). The reproduction lock in `requirements.txt` now uses the measured core versions, including `threadpoolctl==3.8.0`, and pins the observed transitive dependencies rather than the earlier proposed versions. A fresh Python 3.11 virtual environment used only PyPI wheels (`pip install --only-binary=:all: -r requirements.txt`). `pip check` passed and all 24 version pins matched, including every package version recorded in `compute.json`. That environment passed the eight self-tests, reconstructed the private cohort manifest byte for byte from the pinned archives, and reproduced all 17 published summary CSVs byte for byte from the study-ID evidence, plus the focal decision data with aggregation timing excluded. This was a postprocessing replay, not a fresh scoring run at every cap. The separate original clean refit and recalibration check is in `results/manifests/reproduction_check.json`.

## Memory and time

The **original scoring workers' peak RSS was not recorded**. The numbers below come from a separate, post-audit validation job with one allocated CPU and 4,096 MB allocated memory. The memory column reports **measured process peak resident memory** (Linux `getrusage(RUSAGE_CHILDREN).ru_maxrss`, fresh subprocess per command, KiB converted to MiB), not the allocation, simultaneous-worker memory, or an upper bound for full scoring/fit jobs. The RF checks load the archived fit, compute the grouped reference (plus the exhaustive reference for ACS), and run all four estimators at the largest cap on eight cases per dataset; they accumulate no full attempt shard and produce no research outcomes. Reproduce these targeted probes with `python -m shap_audit.profile_worker --private-work "$WORK" --dataset german` (or `acs`) and a process memory monitor. The main commands and thread settings are in [README.md](README.md).

| Validation process | Peak RSS (MiB) | User + system CPU (s) |
|---|---:|---:|
| Eight unit tests | 325.0 | 2.57 |
| Reconstruct public-data cohorts from pinned archives | 334.0 | 8.34 |
| Replay all public summaries from exported evidence | 390.6 | 34.24 |
| German RF grouped + largest-cap probes (8 cases) | 343.2 | 6.56 |
| ACS RF grouped/exhaustive + largest-cap probes (8 cases) | 349.2 | 6.01 |

Primary measured process time was about 4.50 CPU-hours as itemized in `compute.json`; it does not include these probes. The fresh wheel-lock validation above adds 57.72 CPU seconds across its five measured processes. Separate original checks recorded another 54.49 process CPU seconds of independent fitting (counting the shared ACS boosted fit once) and 98.87 seconds for the 15 regenerating calibration workers, plus 27.13 seconds for the first full public-summary replay. These are logged sections of validation, not an exhaustive accounting of installation, data retrieval, file transfer, setup, other smoke tests, or other orchestration. Timings are observations on this hardware and load, not a requirement or guarantee for other systems.

## Storage

Summing file payload bytes, the integrated evidence at paper-repo `26de06d8d57e` (`analysis/results/`, Git LFS objects materialized, before the resource metadata in `results/manifests/resource_validation.json`) is 222,100,052 bytes (211.81 MiB), including 196,603,023 bytes of raw attempt/timing shards and 19,982,565 bytes of derived attempts/case data. The original scratch work tree at the time of this audit used 213,553,972 file bytes (203.66 MiB); the two pinned downloaded ZIPs total 70,143,753 bytes (66.89 MiB). These figures exclude filesystem metadata, code, dependency wheels/environments, Git history and duplicate LFS cache storage. A working rerun may keep the release, archives and scratch tree concurrently; these are snapshot sizes, not peak temporary-disk measurements.

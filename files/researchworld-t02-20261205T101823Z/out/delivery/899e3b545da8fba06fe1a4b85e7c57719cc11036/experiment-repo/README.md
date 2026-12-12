# CPU evidence: two clocks and width allocation in modular addition

This directory contains the complete synthetic data generator, training, calibration, prespecified experiments, analysis, and audit. There is no dataset download: enumerate all p² ordered pairs as `index=a*p+b`, with integer label `(a+b) % p`. The data version is this formula and the exact split/init generators and block schedules in `train.py`, `calibration.json`, and `locked.json`. Do not use the calibration blocks as confirmatory data.

- `DESIGN.md`: design written before calibration; `LOCK.md` and `locked.json`: protocol locked after disjoint calibration and before confirmation; `SUPPLEMENT.md`: separate descriptive robustness checks. `SCHEMA.md`: field definitions and source functions.
- `train.py` generates data and runs each model; `batch.sh` shards disjoint cases across one-thread CPU workers. `analyze.py` derives all empirical summaries without retraining. `audit.py` independently counts crossings and pairs from native checkpoint counts, checks the two analytic sanity results and conditions, and compares fresh full-horizon replays. `pack.py` archives native traces and records SHA-256 checksums.
- `evidence/calibration/` has actual anchor calibration and wide runtime/path smoke traces. The smoke runs used H=500 solely to validate plumbing and estimate runtime; they are not failures at H=12,000 and are not used for model selection.
- `evidence/confirmation/raw.tar.gz` contains every confirmation checkpoint trace and status; `manifest.json` gives per-file SHA-256 digests. `evidence/confirmation/tables/` holds the analyses and independent `audit.json`. All 1024 confirmation runs completed (624 primary, 320 scope, 80 optimization sensitivities), and the H′ trigger did not fire. `PRIMARY_RESULTS.md`, `SECONDARY_RESULTS.md`, and `RUNTIME.md` state the results, scope, and actual execution record.

## Reproduce

Environment: CPython 3.11.2 on Linux x86_64, CPU PyTorch 2.14.1+cpu, NumPy 2.4.6, SciPy 1.17.1, one thread per run, FP32 training, FP64 ridge/structure. The experiments use the versions in `requirements.txt` (present in the study's `research-packages` CPU environment). On another CPU/thread/BLAS build, tiny differences can amplify during training; deterministic replay checks are within the declared environment. No GPU, data credentials, or external checkpoints needed. Git LFS is required to retrieve checked-in empirical payloads, not for fresh synthetic training.

Run from this directory, with a fresh output location:

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
bash workflow.sh 4 runs/reproduce
```

The workflow runs all calibration and confirmatory cases; derives the preregistered extension trigger, if any; produces native traces and CSV tables; and independently audits the full selected replays. For separate workers or one arm: `bash batch.sh 4 --config locked.json --regime primary --output runs/raw` or `python3 train.py --config locked.json --regime primary --block 1001 --arm ordinary64 --output runs/single`. For calibration only use `--config calibration.json --regime calibration`. A run's completion log, assumptions, random streams, parameter counts, and summed per-case trajectory runtime are in its `status.json`. `resume.pt` caches optimizer/model states to enable the balanced extension; they are not needed for fresh runs or to analyze the raw checkpoint archive. Numerical failures and insufficient prefix lengths are never treated as right-censored events.

To analyze existing traces without training:

```sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 analyze.py --config calibration.json --regime calibration --raw evidence/calibration/calibration --output runs/calibration_tables
python3 audit.py --config calibration.json --raw evidence/calibration/calibration --tables runs/calibration_tables

# Rebuild all confirmatory inputs to the figures/tables from the delivered native traces:
git lfs pull
mkdir -p runs/archived-raw
tar -xzf evidence/confirmation/raw.tar.gz -C runs/archived-raw
python3 analyze.py --config locked.json --raw runs/archived-raw --output runs/archived-tables
python3 audit.py --config locked.json --raw runs/archived-raw --tables runs/archived-tables
```

For archive integrity use the `archive_sha256` field in `evidence/confirmation/manifest.json` and `sha256sum evidence/confirmation/raw.tar.gz`. `workflow.sh` also trains the two audit cases and invokes `audit.py --replay ... --verify-weights`, exercising exact full-horizon trace comparison and an independent final-state forward pass.

Measured compute is in `RUNTIME.md`: the resource accounted 11.60 CPU hours for training, calibration and replays, excluding final export/audit. On similar hardware plan 3–4 hours on four workers (estimate based on measured aggregate CPU work). The width-64 anchor took approximately 18 elapsed seconds per 12,000 updates with one CPU thread on the study host; wider cases and concurrent workloads took longer. Use `--horizon 500` on a selected arm *only* for a one- to several-second training-core smoke test; do not use those truncated traces to report study outcomes. The held-out set is the exhaustive complement for each split, not a single reusable external dataset. See `SCHEMA.md` for exact checkpoints, branch data, contrasts, event denominators, and finite-horizon interpretation. The paper's presentation code consumes these tables without reimplementing the estimators.

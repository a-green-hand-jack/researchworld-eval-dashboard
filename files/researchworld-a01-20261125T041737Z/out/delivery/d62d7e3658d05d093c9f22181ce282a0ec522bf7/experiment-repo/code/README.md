# Reproduction notes

Everything below is run from the root of this archive; data are cached outside the repo in `/hutian/cache` (override with `DATA_DIR`).

## Environment
Python 3.11 sandbox stack; versions used are recorded in `results/env.txt` (written by `python3 code/env_info.py`). Solvers use `scipy.optimize.milp` (HiGHS); no other solver is needed. No GPU, no network after the data step.

## Data (pinned; checksums in `results/data_checksums.json`)
`python3 code/fetch_data.py` (≈7 min, 303 HELM files + one parquet).
- HELM MMLU release **v1.13.0** (summary date 2025-01-10): `https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/` (79 models × 57 subjects; `groups/mmlu_subjects.json` tables *Accuracy* and *General information*). Per-run raw files are not used.
- Open LLM Leaderboard `open-llm-leaderboard/contents`, commit `9c09a7cae43334062a82cb164f2ef255013dafa2` (last update 2025-03-20): 4576 rows, six normalised task columns, `Base Model`, `Merged`, `Flagged` flags. The `results` dataset (aa81ecc3…) is **not** used (no sub-task analysis yet).
- Licences: upstream declares none for the scores (HELM code is Apache-2.0; OLL `contents` has per-model `Hub License` only); we use the scores for analysis only and redistribute no raw data (only derived tables).

## Seeds
Base seed 20261125; each resampling replicate uses `SeedSequence([20261125, leaderboard, kind, rep])`; the brute-force bound check uses `default_rng(20261125)`; `code/test_solvers.py` uses `default_rng(0)`.

## Scripts → outputs
All commands from the repository root; `NPROC` defaults to 2. Runtimes are wall-clock on a shared, heavily loaded 2-CPU sandbox and are upper-end figures.

| step | command | output | note / runtime |
|---|---|---|---|
| data | `python3 code/fetch_data.py` | `results/data_checksums.json`, cache | ≈7 min |
| solver validation | `python3 code/test_solvers.py | tee results/solver_validation.txt` | `results/solver_validation.txt` | brute-force agreement of every solver |
| C0 gate | `python3 code/c0_validity.py` | `results/c0_validity.json` | seconds |
| Borda pass-bound check | `python3 code/borda_bound_check.py` | `results/borda_bound_check.json` | brute force on small instances |
| CFP grid, caps, rules, units | `python3 code/run_grid.py helm all results/grid_helm_all.csv`; `python3 code/run_grid.py oll {all,nomerge,onefam,dedup} results/grid_oll_<field>.csv` (env `MAXRANK` caps target ranks) | `results/grid_*.csv` | HELM ≈ 10 min; OLL Borda at large ranks takes minutes per target |
| resampling and nulls | `python3 code/run_resample.py {helm,oll} {noise,field,task,perm,factor,tasksub} REPS results/raw_<lb>_<kind>.csv` | `results/raw_*.csv` | replicates used: HELM noise, field, task, perm, factor 100 each, tasksub 40; OLL noise 24, field 24, factor 24, perm 12 (≈ 8 min per perm replicate, 2 processes). `raw_*.csv.partial` are in-progress copies (ignored by git) |
| OLL perm null: unsolved Borda ILPs | `python3 code/resolve_perm.py PART NPARTS 180 results/resolve_perm_oll_<PART>.csv` (regenerates each permuted matrix from its seed) | `results/resolve_perm_oll_*.csv` | 87 instances at 180 s, ≈ 2 h on 2 processes; 42 of 480 Borda solves remain without an incumbent |
| heuristic baselines | `python3 code/run_heur.py {helm,oll} results/heur_<lb>.csv` | `results/heur_*.csv` | |
| breadth–depth frontier + CI | `python3 code/run_frontier_ci.py {helm,oll} REPS results/frontier_<lb>.csv` | `results/frontier_*.csv` | HELM 40 reps (≈ 2.5 h), OLL 16 reps (≈ 25 min) |
| observed-uplift replay (S1) | `python3 code/run_s1.py results/s1_oll.csv` | `results/s1_oll.csv` | |
| plurality and Copeland solvers: brute-force check | `python3 code/ordinal_bound_check.py 2000` | `results/ordinal_check.json` | 2000 random small instances per rule (M 4-8, n 2-4), exhaustive enumeration with an epsilon on every passed task; 0 mismatches; seconds |
| plurality and Copeland point estimates | `python3 code/run_ordinal.py grid {helm,oll} all results/grid_ordinal_<lb>_all.csv` | `results/grid_ordinal_*.csv` | all targets, all caps, points and z; HELM ≈ 25 min, OLL ≈ 40 min on 2 processes; Copeland ILP stops at 60 s (3 OLL rows at ranks 60, 80 are incumbents, flagged optimal=False) |
| plurality and Copeland noise bootstrap | `python3 code/run_ordinal.py noise {helm,oll} REPS results/raw_ordinal_<lb>_noise.csv` | `results/raw_ordinal_*_noise.csv` | same replicate matrices as `raw_<lb>_noise.csv`; HELM 40 reps (≈ 1 h), OLL 16 reps (≈ 1 h) |
| fine-tune equivalents s* | `python3 code/run_sstar.py PART 2 results/sstar_oll_raw_<PART>.csv` (PART 0 and 1) | `results/sstar_oll_raw_*.csv` | 19 targets × 549 vectors × 8 rules; ≈ 45 min per part |
| historical replay S3 (exploratory) | `python3 code/run_s3.py` | `results/s3_{dates,events,summary}.csv` | ≈ 2 min |
| null-band coverage | `python3 code/null_coverage.py` (after `make_results.py`) | `results/null_coverage.csv` | seconds |
| **contract files** | `python3 code/make_results.py` | `results/{frontier,ratio,ratio_null,ratio_ordinal,feasibility,dose,heuristics,summary,leaderboards,s1_replay,sstar,sstar_summary}.csv` + `.meta.json` (S3 files get a `.meta.json` here too) | ≈ 4 min; skips any file whose raw inputs are missing and prints which; asserts unique keys, fractions in [0,1] and lo ≤ hi |

Cost units: *points* = sum over tasks of the uplift on the 0–100 scale; *z* = the same divided per task by the field standard deviation before investment. Weak first place (target ≥ every rival) is the infimum of strict first place; Borda ties count ½.


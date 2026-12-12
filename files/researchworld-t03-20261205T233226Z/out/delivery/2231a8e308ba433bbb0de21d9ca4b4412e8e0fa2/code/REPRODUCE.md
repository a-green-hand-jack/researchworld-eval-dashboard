# Reproducing the analysis

Everything the paper quotes is read from `results/` (data dictionary: `results/README.md`; every quoted number with its account: `results/numbers.json` / `numbers.md`).
`code/` holds the code that makes those files; in the delivered paper repository `results/` is a sibling of `code/` and `code/results` is a symbolic link to it, so every script writes to `results/` when run from `code/`. Nothing here needs a GPU. All paths below are relative to `code/`.

## 1. Environment

| | |
|---|---|
| Python | 3.11.2 |
| numpy / scipy / pandas / pyarrow | 2.4.6 / 1.17.1 / 3.0.6 / 26.0.0 |
| scikit-learn | 1.9.1 |
| shap | 0.51.0 (library KernelSHAP `lib` and the interventional TreeSHAP validity check) |
| torch | 2.14.1+cpu (MLP) |
| folktables / openml | 0.0.12 / 0.15.1 (data download only) |

`pip install numpy==2.4.6 scipy==1.17.1 pandas==3.0.6 pyarrow==26.0.0 scikit-learn==1.9.1 shap==0.51.0 folktables==0.0.12 openml==0.15.1` and torch from the CPU wheel index
(`pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cpu`). Run every script with `python3 -I`.
Two environment variables: `SHAPSTAB_WORK` (large intermediate files; default `/hutian/work`; about 9 GB for the value tables, 2 GB for the runs) and `SHAPSTAB_RAW` (downloaded data; default `/hutian/data/raw`).
Unit tests: `python3 tests/test_game.py && python3 tests/test_metrics.py` (value tables vs closed forms, TreeSHAP, efficiency; metrics) — both end with `ok`.

## 2. Data
`python3 scripts/fetch_data.py` (network): German credit (UCI 144), Pima diabetes (OpenML 37 v1), ACS income California 2018 1-year (folktables).
Give Me Some Credit (OpenML 46929) returned HTTP 404 on 2026-12-05 and is **not used** (see section 7). Splits and subsampling are fixed by seed in `src/shapstab/data.py`
(70/30 for Pima and German, 20 000 training rows for ACS). German subsets `german10/14/17` are the first d columns of a fixed random permutation of the 20 attributes, with the models retrained on them.

## 3. The pipeline, step by step (one cell = dataset × model; datasets pima, acs, german, german10, german14, german17; models lr, rf, gb, mlp)
| step | command | output (in `$SHAPSTAB_WORK`) | cost per cell |
|---|---|---|---|
| 1 fit the models, fix the K=50 background and the instance sets | `python3 scripts/prep.py DATASET` | `prep/DATASET.pkl`, `prep/DATASET_models.json` | seconds |
| 2 exact value tables v(S) of all 2^d coalitions and exact Shapley values φ\* | `python3 scripts/tables.py DATASET MODEL LO HI` (instances LO..HI-1; shards) | `tables/DATASET_MODEL_LO_HI.npz` | German d=20: RF ≈ 200 s per instance, GB ≈ 40 s, MLP ≈ 500 s, LR ≈ 15 s (single core, shared host); Pima/ACS minutes. `scripts/launch_tables.sh`, `scripts/launch_daxis.sh` shard them; `scripts/ibex_tables.py` runs shards in parallel on one cluster node |
| 3 simulate R=100 runs of `ks`, `ks_cl`, `perm` at the 11 budgets for every instance, by lookup in the table | `python3 scripts/run_cell.py DATASET MODEL` | `runs/DATASET_MODEL.npz` | 2–10 minutes (German) |
| 4 library KernelSHAP runs | `python3 scripts/run_lib.py DATASET MODEL LO HI [R] [BUDGET_INDEXES\|all] [OUTDIR_NAME]`; `scripts/launch_lib.sh` has every call | `runs_lib/`, `runs_lib2/` | German R=100 at 3 budgets ≈ 1–2 h per 25 instances (RF/MLP slowest) |
| 5 per-case scores of every run | `python3 analysis/score_cell.py DATASET MODEL` (after step 4 for the `lib` arrays; `--lib-only` style rescore: see the function `main(..., lib_only=True)`) | `scores/DATASET_MODEL.npz` | seconds |
| 6 model non-additivity (H2) and per-instance table (H1) | `python3 analysis/nonadditivity.py DATASET`; `python3 analysis/instance_level.py DATASET MODEL` (main cells) | `nonadd/`, `inst/` | minutes |
| 7 E7 refits (bootstrap-refit noise) | `python3 scripts/e7_refit.py DATASET MODEL [50 [LO HI]]` (German in shards, `scripts/ibex_e7.py`) | `e7/` | German RF/MLP ≈ 20–60 min per shard on a cluster node |
| 8 validity checks | `python3 scripts/validity.py` (→ `results/validity.json`), `scripts/validity_lookup.py`, `scripts/validity_trees.py DATASET` (TreeSHAP vs exact tables), `scripts/e0d.py DATASET MODEL` (prefix-of-stream vs fresh runs), `scripts/timing.py DATASET` (→ `results/timing_DATASET.csv`) | `validity_trees_*.json`, `e0d/` | minutes |
| 9 E4a synthetic interaction family | for each ρ·100 in 0 10 25 50 75 100 and seed 1 2 3: `SHAPSTAB_WORK=/hutian/work_synth python3 scripts/e4a_synth.py RHO100 SEED`, then `SHAPSTAB_WORK=/hutian/work_synth SHAPSTAB_OUT=results/synth python3 analysis/summarize.py`, then `SHAPSTAB_WORK=/hutian/work_synth python3 analysis/e4a_summary.py` | `results/synth/`, `results/e4a_*.csv` | 18 cells × ≈1 min |
| 10 certificate (H5) | `python3 analysis/certificate.py ks`, `... ks_cl`, `... perm`, then `python3 analysis/certificate.py merge`; `python3 analysis/cert_bins.py`; `python3 scripts/fine_grid.py DATASET MODEL` for the 12 main cells (one core each, ≈ 2–20 min; writes `$WORK/fine/`), `python3 analysis/export_fine.py`, `python3 analysis/escalate.py` | `cert/`, `results/cert_auc_ece.csv`, `cert_reliability_bins.csv`, `cert_escalation.csv` | ≈ 20 min each estimator (2 cores, 8 GB); escalate ≈ 2 min (vectorised over clusters) |
| 11 result files | `bash scripts/run_pipeline.sh` (runs, in order: `summarize`, `export_tidy` (with invariant checks), `h1h2_summary`, `lib_check`, `e1b`, `e3`, `e7_summary`, `export_instance`, `daxis`, `bigrun`, `export_validity`, `controls`, `paper_numbers`) | `results/*` | ≈ 20 min, one core |

Seeds: every estimator run uses `SeedSequence([crc32(cell name), instance, repeat])` (library runs `[crc32(cell), instance, repeat, budget index, 77]`); the coalition stream of a repeat is the same for every
budget (prefixes) and shared by `ks` and `ks_cl`; models are fit with seed 0; the instance sets, the background and the E7 refits have their own fixed seeds (`scripts/prep.py`, `scripts/e7_refit.py`); bootstraps use `numpy.random.default_rng` with the fixed seeds in each script. Re-running a script reproduces its file to the last digit on the same library versions.

## 4. Which script makes which file
| result file(s) | script | what the paper reads from it |
|---|---|---|
| `verdicts.csv`, `operating_points.csv` → `setting_level.csv`, `operating_points_tidy.csv`, `model_level.csv` | `analysis/summarize.py`, `analysis/export_tidy.py` | Table 1 (model AUC/accuracy), Fig 1–2, Table 2: reliability, verdicts, operating points |
| `instance_level.parquet`, `h1_*.csv` | `analysis/instance_level.py`, `analysis/export_instance.py`, `analysis/h1h2_summary.py` | Fig 3 (H1 Gaussian plug-in) |
| `h2_*.csv`, `e4a_*.csv`, `synth/` | `analysis/h1h2_summary.py`, `scripts/e4a_synth.py`, `analysis/e4a_summary.py` | Fig 4 (non-additivity vs operating point, real and synthetic) |
| `lib_check.csv` | `analysis/lib_check.py` | library vs simulated KernelSHAP (E0 d') |
| `e1b_*.csv` | `analysis/e1b.py` | estimator comparison (C7) |
| `e3_*.csv` | `analysis/e3.py` | budget rule from a pilot σ (C3/E3) |
| `e7_context_ratio.csv` | `analysis/e7_summary.py` | explainer noise vs refit noise (Fig 6/context table) |
| `daxis.csv` | `analysis/daxis.py` | operating point vs d (E5) |
| `cert_*.csv`, `fine_grid_top1.npz` | `analysis/certificate.py`, `analysis/cert_bins.py`, `scripts/fine_grid.py`, `analysis/export_fine.py`, `analysis/escalate.py` | Fig 5, Table 3 (certificate, utility, escalate-vs-uniform) |
| `controls.csv` | `analysis/controls.py` | leave-one-out and τ controls of H2/E4a (claims table) |
| `bigrun_control.csv` | `analysis/bigrun.py` | one large run vs the mean of four small runs (E6 control) |
| `validity*.json`, `e0d.csv`, `timing_*.csv` | `scripts/validity*.py`, `analysis/export_validity.py`, `scripts/e0d.py`, `scripts/timing.py` | validity table, Table 1 seconds |
| `numbers.json`, `numbers.md` | `analysis/paper_numbers.py` | every number quoted in the text |
| per-case scores (`results/per_case/DATASET_MODEL.npz`, one file per cell; Git LFS) | `analysis/score_cell.py` | the complete set behind every file above |

The figure and table scripts are in `figures/` (owner: the presentation role); they read only the files of `results/`.

## 5. Compute actually used
The ledger is in `results/numbers.md` (keys `compute.*`): value tables, estimator runs and E7 refits are metered from the per-file `seconds`; library runs, scoring, certificate, E4a, validity checks and timing are not metered
(each minutes to about one hour on one core). The host was shared and heavily loaded, so seconds are upper bounds; the timing table records the load at measurement. All jobs are CPU-only; a 4-core sandbox plus the shared local host and (for the German RF/MLP value tables and E7 refits) CPU nodes of a cluster.

## 6. Checks run before a file is delivered
`analysis/export_tidy.py` asserts: no duplicated (dataset, model, estimator, claim, estimand, budget, instance set, τ) row; 100 instances per set; repeats 100 (library rows 20 or 100); 11 budgets per series; shares and reliabilities of the verdict claims in [0, 1]
(descriptive means such as `rel_l2_mean` can exceed 1 and are checked ≥ 0); no duplicated operating point; the operating point equals the smallest grid budget whose verdict row meets condition (ii).
`analysis/e7_summary.py` checks that the refit shards cover instances 0–50 without gap and that the refit models agree across shards (equal refit test AUC);
`scripts/e0d.py` checks that the stored prefix-of-stream runs are distributed as freshly seeded single-budget runs (identity for the same seed; paired z over instances);
`scripts/validity*.py` check the tables against closed forms (additive and interaction games, d=8, 12), the lookup models against scikit-learn, and the exact values against interventional TreeSHAP.
Values and tolerances are in `results/numbers.md` (keys `validity.*`).

## 7. What was cut or not run (and why)
- **Give Me Some Credit** (OpenML 46929): download returned HTTP 404; the loader exists in `src/shapstab/data.py` but no result uses it.
- **Arrhythmia and any dataset with d ≫ 20**: an exact reference needs 2^d coalitions (2^279 for Arrhythmia); the d axis inside the study is German with d = 10, 14, 17, 20 only.
- **d > 20 arm (Spambase, d=57; LR/GB/RF with TreeSHAP or closed-form exact φ\*)**: not completed at this delivery (planned as optional; no claim depends on it).
- **Slack et al. Bayesian KernelSHAP and the Shapley-bandit (Kolpaczki) baselines**: not implemented; no claim depends on them.
- **Reference-half ceiling**: moot — the reference is the exact value (no reference noise).
- **Library runs on d=20** are R=100 only at j = −1, 0, +1 (R=20 at the other budgets) and only for the 100 population instances; Pima/ACS library runs are R=20 at every budget and exact at the default budget (d ≤ 11).
- **d-axis cells** (german10/14/17): 100 population instances only, no margin-stratified set, no library runs, not in H1/H2/E1b/E3/E7/certificate.
- **E7 on German** covers the first 50 population instances and 5 refits; the ratio's interval reflects instances, not the seed variance of the refits.
- **Operating points at the grid floor.** Many (cell, claim) operating points equal the smallest grid budget (a floor: the true point is at or below it); E3 cannot test these, and the data files mark them (`op_measured_at_or_below_m0`).
- **TreeSHAP validity**: Pima RF differs from the exact table by 1.4e-4 absolute (5.5e-4 of max|φ\*|), unexplained (ACS and German agree to ≈1e-8 relative; the TreeSHAP library casts to float32 internally); GB is checked in log-odds.

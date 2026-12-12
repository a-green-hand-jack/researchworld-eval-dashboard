# Reproducing the experiments

Environment (what the results were produced with): Python 3.11.2, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, xgboost 3.2.0, shap 0.51.0,
folktables 0.0.12, openml 0.15.1 (`pip freeze` lists the rest).  CPU only.  All paths below are relative to `code/`; heavy intermediate files go to `/hutian/work/{cache,raw,analysis,...}`.

## Data (`shapreli/data.py`; `python -m shapreli.data` loads and prints each dataset)
| dataset | source as used | n × d | label |
|---|---|---|---|
| `pima` | OpenML `diabetes` (id 37, v1; Pima Indians Diabetes) | 768 × 8 | tested_positive |
| `acs_income`, `acs_employment`, `acs_pubcov` | folktables 0.0.12 `ACSIncome / ACSEmployment / ACSPublicCoverage`, ACS PUMS 2018 1-year person file, **California only**, fixed random subsample of 30 000 rows (seed 1234, same for all runs) | 30 000 × 10 / 16 / 19 | task label |
| `german` | UCI Statlog German Credit (id 144), categorical columns integer-coded; `y=1` = bad credit risk | 1000 × 20 | |
| `arrhythmia` | UCI Arrhythmia (id 5), missing values median-imputed; `y=1` = any arrhythmia | 452 × 279 | |

Licences as listed by the sources (not verified by us beyond the source pages): UCI datasets CC BY 4.0; ACS PUMS is US Census Bureau public data; folktables MIT; leverageshap sampler MIT (`third_party/LICENSE.leverageshap`).

## Pipeline (one command per stage; each takes `--dataset`)
1. `scripts/tabulate.py --dataset D --seeds S --models M --out /hutian/work/cache` — fits model M on the seed-S split, tabulates v(x_i, S) for all 2^d coalitions of the N explained instances and computes the exact Shapley values by enumeration; writes `cache/D_sS_M.npz` (T, phi, auc, acc). Cost grows as 2^d·N·b model evaluations (Pima 1–10 s, ACS-Income 1–3 min per model, ACS-Employment ≈ 7+ min, German hours).
2. `scripts/run_est.py --dataset D --est E --budgets 20 50 ... --cache /hutian/work/cache --out /hutian/work/raw` — R=30 runs of explainer E at each budget for every instance of every cached model configuration → `raw/D_E_mM.npz` (φ̂ [config, instance, run, feature]).
3. `scripts/instance_metrics.py --dataset D` → `/hutian/work/analysis/instance_metrics_D.parquet`;  `scripts/summarize.py --dataset D --out ../results` (flags, verdicts, bootstrap CIs → `results/instance_level_D.parquet`, `results/cells_D.csv`); `scripts/per_run.py --dataset D --out ../results` → `results/runs_D.parquet`; `scripts/model_table.py` → `results/datasets_models.csv`.
4. E0: `scripts/validate_shap.py`, `scripts/validate_perm.py`.  E2: `scripts/bg_noise.py`.  E3: `scripts/retrain_var.py`; `scripts/noise_sources.py` puts the E2/E3 outputs on one footing → `results/noise_sources.csv`.
5. E4 (does disagreement among r runs flag an unreliable run, and is averaging r runs better than one run at r·m?): extra budgets 60/150/300/600 (Pima, ACS-Income) or 60/150/300/600/1500/3000/6000 (ACS-Employment, German; d≥16 base budgets go to 2000) are run for kernel, leverage and permutation with `run_est.py --out /hutian/work/raw_e4`, then `scripts/diagnostics.py --dataset D` and `scripts/z_fewruns.py --dataset D --out ../results` → `results/e4_*`.  Arrhythmia has no e4 files.
6. E5 (high dimension, Arrhythmia d=279; exact references without enumeration: closed form for LR, interventional TreeSHAP for XGBoost, see `results/README.md`; summaries via the same `instance_metrics.py`/`summarize.py`/`per_run.py` with `--dataset arrhythmia`): `scripts/highd.py`.

Implementation notes that affect results: `kernel` (shap-style KernelSHAP) solves the weighted least squares by a minimum-norm pseudo-inverse (`estimators._wls_operator`), because sampled designs at small m are rank-deficient; `kernel_unbiased` counts the budget m as *distinct* coalitions (repeats of a coalition are free), so near m = 2^d−2 it becomes near-enumeration; `permutation` stops at whole antithetic pairs, so the number of evaluations used can be below m (small m, small d) or above it (one pair already costs more: m=20 on ACS-Employment and German, m=500 on Arrhythmia); the number used is recorded as `mean_evals` in `cells_*.csv` and is what equal-cost comparisons use.

`results/README.md` is the data dictionary; `results/STATUS.md` says what has finished.  Randomness: every coalition design is seeded by `np.random.default_rng([dataset-id, explainer-id, m, instance, run])` (`run_est.py`), model seeds are 0,1,2, so reruns reproduce the raw arrays bit-for-bit on the same library versions.  Jobs ran on a shared host (1 CPU each); runtimes in `results/compute_log.csv`.

7. Derived tables: `scripts/sensitivity.py` (threshold sweep), `scripts/z_fewruns.py --dataset D` (noise-normalised gap from r runs), `scripts/paper_numbers.py` (numbers quoted in the paper); all read `results/` (z_fewruns also the raw runs).

## Paper figures and tables -> script -> input
Figures and tables are generated from `results/` by figtab-repo's scripts, delivered in `figures/generators/` (one script per output; `figures/README.md` maps every file in `figures/` to its script and its input files). To rebuild all of them from this repository's results, from `figures/generators/` run `sh build_all.sh ../../results ..` (about 90 s).
Which of the pipeline steps above produces each input:
| Input in `results/` | Read by | Step |
|---|---|---|
| `cells_{pima,acs_income,acs_employment,german}.csv` | F2, F3, T2 | 1-3 |
| `cells_arrhythmia.csv` | F2 (Arrhythmia panel), F8, T2, T4 | 6 |
| `instance_level_*.parquet` | F4, F5 | 1-3 |
| `noise_sources.csv` | F6 | 4 (E2, E3) |
| `e4_equalcost_instances_*.parquet`, `e4_flags_*.csv` | F7 | 5 (E4) |
| `datasets_models.csv` | T1 | 3 |
| `sensitivity_summary.csv` | T3 | 7 |
Numbers quoted in the text that are not read off a figure or table are in `results/paper_numbers.csv` (step 7, with a definition per row).

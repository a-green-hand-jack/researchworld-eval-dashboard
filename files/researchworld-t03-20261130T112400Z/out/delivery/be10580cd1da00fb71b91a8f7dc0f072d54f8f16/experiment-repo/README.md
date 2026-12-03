# Code for "Would a rerun tell the same story? Single-run reliability of SHAP attributions on tabular models"

Everything here is computed by the scripts in `src/` from the public datasets below with fixed seeds. Nothing in the result tables is typed in.

## Environment
Python 3.11.2, numpy 2.4.6, pandas 3.0.6, scipy 1.17.1, scikit-learn 1.9.1, shap 0.51.0, xgboost 3.2.0, folktables 0.0.12, openml 0.15.1, pyarrow 26.0.0 (`requirements.txt`).
All runs were CPU only (Intel Xeon Gold 6230, 1 thread per job via OMP/OPENBLAS/MKL_NUM_THREADS=1; jobs of 2 CPUs each on a shared, heavily loaded host; wall-clock times below therefore overstate the work).

## Data (`python3 src/fetch_data.py`, directory `$SHAPREL_DATA`, default `/hutian/data`)
| dataset | source | version | licence |
|---|---|---|---|
| German Credit (d=20, n=1000) | UCI Statlog, dataset 144 | static zip, UCI page of 2023-08-10 | CC BY 4.0 |
| Pima Indians Diabetes (d=8, n=768) | OpenML id 37 | version 1 | Public |
| Give Me Some Credit (d=10, n=150000) | Kaggle `cs-training.csv` | **deviation**: OpenML 46929 returned 404 for its data file here, so the original Kaggle file (sha256 1bd46da4...) was taken from the Hugging Face mirror `algcache/GiveMeSomeCredit` | Kaggle competition data (see source) |
| ACSIncome (d=10), ACSPublicCoverage (d=18) | folktables 0.0.12, ACS PUMS 2018 1-Year person file, Michigan | `psam_p26.csv` | folktables MIT; ACS PUMS public census data |
Arrhythmia, SVM and the other optional extensions were not run (see `results/tables/cells_not_run.parquet`).

## Design in one paragraph
One model per (dataset, model, retrain seed); interventional Shapley game with one player per original feature and background m=100; explainers: A_K (shap 0.51.0 `KernelExplainer` as shipped), A_P (shap `PermutationExplainer`, max_evals=500; the grid represents it by D at 500, validated against the library on a subset: `cross_explainer`, pair `A_P_vs_D500`), B (paired Kernel SHAP, `l1_reg=0`, our implementation), D (antithetic permutation sampling). Budgets are in coalitions (x100 model evaluations). References: LR closed form; TreeSHAP for RF and XGBoost; full enumeration for MLP (own vectorised code). Verdict rule: see `src/analyze.py` (`cell_test`, Clopper-Pearson) and `src/tables.py` (`verdict_table`).

## Seeds
Dataset split seed 0 always (identical test instances across retrain seeds); model seed `s`; background rows RandomState(1000+bg seed); instance subset and explainer runs seeded by `run_seed(dataset, kind, seed, instance, arm, budget, run)` (a hash, `src/grid.py`). E3 retrain contrast uses `--sampler-seed 0` (common random numbers).

## Commands (run from this directory; `results/` is written next to `src/`)
```
python3 src/fetch_data.py                                   # data
bash src/pilot.sh && python3 src/pilot_table.py            # E0 pilot cost -> results/pilot/pilot_cost.csv
python3 src/linear_validation.py                            # E1 -> results/main/linear_validation.parquet (copied into tables)
python3 src/run_cells.py jobs/e2_a.txt main 2               # E2 main grid; job files e2_a, e2_b (german,pima,gmsc,acsincome), e2c_a, e2c_b (acspubcov), e2p (A_P validation subset)
python3 src/run_cells.py jobs/e2x_1.txt main 3              # E2 extension: more instances at d>=12 (e2x_1..3; also rerun the exact references); e2y_1/e2y_2 (A_K, 600 instances, acspubcov), e2z_{lr,rf,gbdt} (A_K, german, 300 = whole test set)
python3 src/run_cells.py jobs/e2w_<dataset>_<model>.txt main 1   # E2 extension part `w`: arm B (2d..default) and D@500 at N=600 (acspubcov) / 300 = whole test set (german), LR/RF/GBDT; also reruns the exact refs at that N
python3 src/run_cells.py jobs/e2s.txt q2d 1                 # what the shipped shap KernelExplainer does at 2d and 4d coalitions (A_kernel default, A_kernel_l1off, B), 100 instances x 5 runs -> results/q2d, table lib_2d (src/lib2d.py)
python3 src/run_cells.py jobs/e3m_german_rf.txt e3m50 1 50  # C4 robustness to the background size (m=50, 200; german RF and acspubcov GBDT) -> results/e3m50, results/e3m200; python3 src/variance_components.py e3m50 ; table variance_sources_bg_m
python3 src/rerun_low_budget_B.py results/main/<cell>__lo.npz # historical: arm B at the two smallest budgets with the rank-aware solver (first 20 `lo` cells only; later cells record it natively)
python3 src/run_cells.py jobs/e3_a.txt e3 2                 # E3 variance components; e3_b, e3c, e3r_a, e3r_b (retrain seeds with common sampler seeds)
python3 src/e4_run.py --dataset german --model rf --N 60 --R 50 --mults 4,8,16,32 --perm-mult 8 --out results/e4   # E4 (each dataset x {rf, gbdt, mlp})
python3 src/variance_components.py e3                       # E3 tables -> results/e3/
python3 src/e4_analyze.py results/e4                        # E4 tables -> results/e4/
python3 src/assemble.py                                     # all delivered tables -> results/tables/ and meta.json
```
Expected cost (CPU, 1 thread; measured, see `meta.json:wall_seconds_per_part`): E2 core ~ see meta; E3 and E4 are of the same order each. The whole study used about 26 CPU-hours including pilots and failed runs.

## Script -> table map (all tables in `results/tables/*.parquet`)
| table | made by |
|---|---|
| instance_agreement, cell_summary (+CIs), cell_tests | `analyze.py` (`cell_rows`, `cell_summary`, `add_verdicts`) via `assemble.py` |
| verdict_table (min-sufficient budget over {2d,4d,8d,16d,s_def}; default verdict also uses 4x default), noise_bias, doubling_effect, cross_explainer, tied_stratum (pass share on non-tied / tied / all instances, CP CIs) | `tables.py` via `assemble.py` |
| variance_components, variance_sources, tied_retrain, model_accuracy | `variance_components.py` (E3) |
| diagnostics, diagnostics_summary, adaptive_curve (with `gain`, `gain_lo`, `gain_hi`: adaptive minus same-cost fixed run, cluster bootstrap over test instances) | `e4_run.py` + `e4_analyze.py` (E4); `meta.json:e4_note` defines labels, splits and base rates |
| tau_sensitivity (tie threshold 0.01-0.10, A_K default and D@500 at d>=12) | `tables.tau_sensitivity` via `assemble.py` |
| noise_bias_strict (noise and bias on the same terms: unanimity of runs vs unanimity of runs equal to the exact top-1, per cell, with the mean agreements) | `tables.noise_bias_strict` via `assemble.py` |
| r10_cell_tests, r10_verdicts (cells with R=20 runs per instance re-tested on 10 runs: first 10 and 20 random 10-subsets) | `tables.r10_check`, `analyze.cell_rows(r_sub, draw, light)` via `assemble.py` |
| agreement_forms, agreement_forms_r10 (unanimity share and mean pair agreement side by side, top-1 and top-3, strata non_tied@0.05 / all; the r10 table on the first 10 runs with the mean/min/max over 20 random 10-subsets) | `tables.agreement_forms`, `tables.r10_check` via `assemble.py` |
| lib_2d (shipped KernelExplainer at 2d/4d, three cells) | `lib2d.py` via `assemble.py` |
| variance_sources_bg_m (background m=50/100/200) | `variance_components.py` on results/e3m50, e3, e3m200 via `assemble.py` |
| linear_validation | `linear_validation.py` (E1) |
| pilot_cost | `pilot.sh` (E0) |
| cells_not_run, meta.json | `assemble.py` |
Figures and tables of the paper are drawn from these parquet files by the generators of the presentation role (`figures/`, `tables/` of the delivery).

## Statistics
Pass shares: exact Clopper-Pearson 95% intervals over instances (the independent unit). Medians, means and cross-explainer agreement: percentile cluster bootstrap over instances (B=2000); doubling effects and the adaptive-policy gain B=1000; E4 AUROC and precision B=500. Exact wording in `meta.json:ci_method`.

## Rank-deficient Kernel SHAP at 2d coalitions (finding and deviation)
At the smallest budget (2d coalitions) the weighted normal matrix of the efficiency-constrained regression of arm B is singular in about 15-22% of runs (fewer distinct coalitions than the d-1 free parameters need). `numpy.linalg.solve` does not raise there; it returns round-off garbage of magnitude up to 1e14-1e31. Our B therefore uses a minimum-norm `lstsq` solution (rcond=1e-12) when cond(A)>1e12 and records the flag `sing__B__<budget>` in the run files; `results/tables/singular_runs.parquet` gives the share per cell (<=0.05% at 4d, 0 from 8d). Results at 2d for arm B are thus those of the rank-aware solver; the shipped library path is arm A_K, which is run as published. Table `lib_2d` (shap 0.51.0 at nsamples=2d and 4d on german GBDT/RF and acspubcov GBDT) shows that the shipped default (`l1_reg="num_features(10)"`) does not produce such values: 0 non-finite and 0 runs above 3x the exact max|phi| in 1500 runs at 2d, but it sets about half of the features to exactly 0 (l1 selection of 10 features); the shipped sampler with `l1_reg=0` has 3-5% of runs above 10x the exact max|phi| (finite, up to 1e31). The 15-22% rank deficiency is therefore a property of the unregularised paired solve (arm B), not of the library default.

## One trained model per cell
The E2 grid trains one model per (dataset, model) (model seed 0), so each E2 verdict is for that trained model; retrain variation appears only in E3 (`variance_components`, `variance_sources`, `tied_retrain`).

## Deviations and caveats (also in the paper)
GMSC source mirror (above); A_P represented by D@500 in the grid; LR excluded from E4 (additive: zero estimator variance); instance counts per cell are in `cell_summary` (N is limited by the test set: German has 300 test instances; exact references limit MLP to N=120; the default-budget A_K cells were extended to the whole test set (German) or 600 instances (acspubcov), the `big` and `P` parts remain at N=60 and N=40); top-3 default-budget verdicts in cells with few non-tied instances are `inconclusive` (power limit, see `verdict_table`); thin or missing cells are listed in `cells_not_run`. The pipeline was carried out by LLM agents; no result was typed by hand.

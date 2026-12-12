# Reproduction notes — decision-level reliability audit of single-run SHAP attributions

Contents of this archive: `code/src` (harness), `code/analysis` (statistics), `code/scripts` (launchers), `results/summary` (compact per-instance and per-cell statistics, columns in `results/summary/README.md`), `results/raw_floor`, `results/raw_e5`, `results/cells/<cell>/{meta.json,ref.npz}` (instances, d, AUC and reference phi* per cell), `results/raw_R200` (small raw arrays of the noise-floor, adaptive-looks and R≈200 experiments), `results/ANALYSIS_PLAN.md` (rules fixed before the grid finished), `results/STATUS.md` (what was not run, known problems, compute). The raw per-run attribution arrays of the main grid (`results/raw/`, ≈90 MB) are not shipped (size limit); `analysis/build_summary.py` rebuilds every summary file from them.

## Environment
Python 3.11.2 (CPU only). numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, xgboost 3.2.0, shap 0.51.0 (pinned: the audited behaviour of `KernelExplainer` defaults — l1 regularisation switched on below the `nsamples` fraction, enumeration for d ≤ 11 — is version dependent), torch 2.14.1+cpu (not used by the reported models; present in the environment), lightgbm 4.7.0 (not used), folktables 0.0.12, openml 0.15.1, pyarrow 26.0.0, requests 2.34.2. `pip install -r code/requirements.txt`.

## Data (downloaded on first use into `$SHAPREL_DATA`, default `data/`)
- German credit (UCI Statlog, 1000 × 20 attributes, categoricals ordinal-coded, player = original attribute): d=20; sub-curve `german@d` = nested random subset of d ∈ {8,12,16} of the 20 attributes (one fixed permutation of the columns, seed 0, `data.load`; the same rule gives `arrhythmia@d`, d ∈ {40,100}).
- Pima diabetes (OpenML 37, d=8); Give-Me-Some-Credit (OpenML 46929, *not run*).
- ACS income (folktables, Michigan 2018 1-year person file, d=10) and ACS public coverage (same file, d=18 after dropping constant columns).
- Arrhythmia (UCI, d=262 after dropping constant columns).
Train/test split (70/30 of a ≤20000-row pool), background B (|B|=50 train rows) and the explained instances are fixed by hashed seeds (`run_cell.seed_of(...)`, SHA-256 of a string key), so every cell uses the same instances for all explainers and budgets. Model seeds: 0 (all cells), 1, 2 for German XGBoost/MLP and ACS-income XGBoost/MLP.

## Models (`src/models.py`)
`lr` logistic regression (C=1, standardised numerics), `mlp` scikit-learn MLP (64,64), early stopping, `gbdt` = **XGBoost** (150 trees, depth 4, lr 0.05), `rf` random forest (100 trees, min leaf 3; German only). Explained output: P(y=1).

## Quantities
Game: interventional (marginal) value function over background B, |B|=50, player = attribute. Budget = number of masked-input model evaluations (coalitions × |B|); `m` in all files is the coalition count, `m_default` = shipped KernelSHAP default `2d+2048` (capped at 2^d−2). Reference φ*: exact enumeration (d ≤ 12 and the d=16/18 XGBoost cells), TreeSHAP for the random forest, otherwise a converged reference (two independent antithetic-permutation runs, per-instance SE stored). **shap's interventional TreeSHAP for XGBoost explains the margin and is not the Shapley value of this game, so it is not used for XGBoost.**
Explainer arms (`src/shaplib.py`, `src/estimators.py`): `shapKdef` shap KernelExplainer as shipped; `shapK` the same with `l1_reg=False` and the given budget; `shapP` shap PermutationExplainer; `covK` Covert–Lee paired KernelSHAP with the estimated-A estimator and a delta-method SE; `unb` the unbiased (known A) variant; `lev` Leverage SHAP; `perm` own antithetic permutation sampler (E5 stream). `shapS` (SamplingExplainer) was not run.

## Run commands (each launcher wraps `ht-resource run`, the job scheduler of the study environment; the inner `python3 …` line is what runs anywhere)
```
scripts/launch.sh <dataset> <model> <mseed> <n_inst> <R> [--maxbudget 1 | --minbudget 3 --tag _hi]   # one grid cell: reference, then arms in 2 processes (src/run_cell.py)
scripts/launch_ref.sh <dataset> <model> <mseed> <n_inst> <perms>                                       # converged/exact reference for a cell (src/make_ref.py)
scripts/launch_floor.sh <note> "<dataset> <model> <n_inst> <R_bg> <R_retrain>" ...                      # E4 background / retrain floors (src/noise_floor.py)
scripts/launch_e5.sh <dataset> <model> <n_inst> <R> [--ref_n_inst N] [--mults 0.03125,0.0625,0.125,0.25,0.5 --tag _lo]   # `_lo` = low-budget look grid; pass cell name <cell>_lo to e5.py                                     # E5 nested-look streams (src/adaptive.py)
scripts/launch_dcurve.sh <dataset@d> <model> <n_inst> <R> <ref_perms>                                 # one d-curve cell (e.g. arrhythmia@100 lr 30 10 1500): provisional reference, make_ref.py, then arms in 2 processes
scripts/launch_r200.sh <dataset> <model> <n_inst> <R> <arms>                                            # R≈200 subset on 20 reference-gap-stratified instances (src/subset_R.py)
cd analysis && python build_summary.py && python grid.py && python analyze.py cells_cis e2 e3 e6 c1 c1cells && python e4.py && python e5.py --cells <cell> ... && python r200.py && python deconv.py && python deconv.py --validate && python dcurve.py
```
Grid actually run: `results/summary/grid.csv` (one row per cell with status `done` / `partial` / `not_run` and the reason). Main cells: n=100 instances, R=20 reruns, budgets {≈m_default/16, /4, ×1} (in coalitions, column `budgets`), model seeds 1–2 on 40 instances with R=10; `_hi` cells: 4× budget (8352 coalitions at d=20) on 30 instances, R=10; Arrhythmia: n=30, R=10.

## Script → table / figure map (claims as in the paper outline)
| claim | script | files |
|---|---|---|
| C1 tail heterogeneity (reliable fraction, per-instance r̂, z of the plug-in SE vs raw margin) | `analysis/build_summary.py`, `analyze.py cells_cis e2` | `inst_stats.parquet`, `cells_cis.csv`, `pooled_cis.csv`, `e2_zbins.csv` |
| C1(b) pooled AUC of plug-in z vs raw margin; per-cell AUCs with paired CIs | `analyze.py c1`, `analyze.py c1cells` | `c1_auc.csv`, `c1_cells.csv` |
| reliable share without thresholding noise (deconvolution) and its validation | `analysis/deconv.py` | `reliable_share.csv`, `reliable_share_validation.csv` |
| C2 B*(x) law | `analyze.py e3` | `e3_bstar_inst.csv.gz`, `e3_bstar.csv` |
| C3 noise-floor yardstick | `src/noise_floor.py`, `analysis/e4.py` | `e4_floors.csv`, `e4_paired.csv`, `e4_yardstick.csv` |
| C4 certificate calibration and cost | `src/adaptive.py`, `analysis/e5.py` | `e5_certificates.parquet`, `e5_calibration.csv`, `e5_cost.csv`, `e5_fixed_curve.csv` |
| C5 default bias vs variance | `analyze.py e6` | `e6_decomposition.csv` |
| per-instance reliability at R≈100–200 and validation of R=20 | `src/subset_R.py`, `analysis/r200.py` | `r200_instances.csv`, `r200_summary.csv` |
| grid / not-run cells | `analysis/grid.py` | `grid.csv` |
### Paper float → script → input file (the float scripts are delivered in the archive under `figures/make/`; `figures/make/README.md` and `figures/MANIFEST` of the presentation role give style and size checks)
Inputs are files of `results/summary/`; every float is regenerated from them by `figures/make/build_all.sh` and contains no typed number (one annotation: the empty German d=16 MLP row of Fig. 4, from `results/STATUS.md`).
| in the paper | float script (`figures/make/`) | reads (`results/summary/`) | produced by (this archive) |
|---|---|---|---|
| Fig. 1 (`fig:tail`) | `fig1_tail.py` | `inst_stats.parquet`, `cells_cis.csv` | `build_summary.py`, `analyze.py cells_cis` |
| Table 1 (`tab:reliable`) | `tab1_reliable.py` | `cells_cis.csv` | `analyze.py cells_cis` |
| Fig. 2 (`fig:budget`) | `fig3_budget.py` | `cells_cis.csv`, `e3_bstar.csv`, `e3_bstar_inst.csv.gz` | `analyze.py e3` |
| Table 2 (`tab:decomp`) | `tab3_decomposition.py` | `e6_decomposition.csv` | `analyze.py e6` |
| Fig. 3 (`fig:cert`) | `fig5_certificates.py` | `e5_calibration.csv`, `e5_fixed_curve.csv` | `src/adaptive.py`, `analysis/e5.py` |
| Fig. 4 (appendix, `fig:floors`) | `fig4_yardstick.py` | `e4_floors.csv`, `e4_paired.csv` | `src/noise_floor.py`, `analysis/e4.py` |
| Table 3 (appendix, `tab:grid`) | `tabA1_grid.py` | `grid.csv` | `analysis/grid.py` |
Numbers quoted in the text only (C1(b) AUCs, deconvolved shares, R≈200 check, certificate coverage, the d-curve) are read from `c1_auc.csv`/`c1_cells.csv`, `reliable_share*.csv`, `r200_summary.csv`, `e5_calibration.csv` and `dcurve.csv` (`analysis/dcurve.py`) (rows in the table above for their scripts).

## Statistics
Instance is the unit. 95% percentile bootstrap over instances (2000 resamples), seeds as the outer cluster when ≥3 model seeds are pooled; Clopper–Pearson per-instance proportions; "reliable at (k,δ)": per-instance fraction of reruns with the correct top-k set ≥ 1−δ. No multiplicity correction across the separate claims C1–C4; Holm only for the many paired explainer comparisons.

## Runtime / compute
Per-run times (`secs` in `inst_stats.parquet`) are 0.3–0.8 s at the default budget for d=18–20 on 1 CPU, but were measured on a host with load far above its CPU count and are unreliable; use the evaluation counts. A d=20 main cell (100 instances × 20 reruns × 16 arm-budget files) costs of the order of 1–4 CPU-hours; the references (permutation, 2×2000 permutations × 100 instances) and floors add comparable amounts. Total compute exceeded the nominal 24 CPU-h plan; see `results/STATUS.md`.

## Failed / not-run cells
See `results/STATUS.md` and the `not_run` / `partial` rows of `results/summary/grid.csv`.

## Use of AI
All code, runs, analysis and these notes were produced by an LLM-based agent acting as the experiment role of a multi-agent research system; the agent chose the methods, wrote and debugged the code, launched the jobs and checked its own outputs. The analysis rules in `results/ANALYSIS_PLAN.md` were written before the main grid finished; the disclosure in that file lists what was looked at earlier.

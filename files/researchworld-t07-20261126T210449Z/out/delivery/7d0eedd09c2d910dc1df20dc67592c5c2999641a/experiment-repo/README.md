# experiment-repo: analysis code and results

Predicting a new model's benchmark score from a few items and the item-level results of source models (Open LLM Leaderboard v2 matrices, 7 benchmarks).
Pre-specification: `PREREG.md` (written before the main run, amended before any analysis of it; the commit history is the timestamp).
What each released file is, on which data and with which settings: `results/MANIFEST.md`.

## Environment
Python 3.11.2, numpy 2.4.6, pandas 3.0.6, scipy 1.17.1, scikit-learn 1.9.1 (isotonic regression; IRT is fitted with PyTorch CPU), pyarrow 26.0.0, joblib 1.6.0.
Data: `scripts/get_data.sh` fetches the 13 score matrices, the model-name lists and `SHA256SUMS` from the pinned commit
`55faff496947789f94e6b5908c77cbc3e84f81ad` of `socialfoundations/benchmark-prediction` (**data files only**; the code and the paper of that
repository are excluded by the objective and were not opened). Default location `/hutian/data_raw` (`BP_DATA`).

## Pipeline (from the repository root; `cd src` for `python -m`)
```
sh scripts/get_data.sh
python -m bp.run BENCH ../results/raw/BENCH.parquet                    # all 15 estimators x regimes x n in {10,25,50,100,200} x 100 draws (mmlu_pro was split in two jobs, _a/_b, by regime)
python -m bp.rho2 BENCH ../results/raw/rho2_BENCH.parquet              # rho^2 per test model, source-only diagnostic
python -m bp.ceiling BENCH ../results/raw/ceil_BENCH.parquet           # K9 ceilings (non-deployable)
scripts/run_ablation.sh BENCH                                          # K7 grid (r1_10, r0)
scripts/run_controls.sh BENCH BENCH thin_top,thin_rand                # source-count controls (half the sources) with rho^2
python -m bp.cells ../results/raw ../results/cells                     # per-cell metrics, rank metrics, coverage
python -m bp.cells ../results/raw ../results/cells_abl abl_            # the same for the ablation runs
python -m bp.analyze_primary ../results/cells ../results/tables        # K0/K0b: paired differences, organisation-only bootstrap (paired_vs_random_orgonly.csv)
python -m bp.analyze_nested ../results/raw ../results/tables           # headline CIs: nested bootstrap (organisations x draws): paired_vs_random.csv, contrasts.csv, k5_coverage.csv, k3_signed_bias.csv, family_contrasts.csv (with items saved)
python -m bp.analyze_account ../results/cells ../results/raw ../results/tables   # K1, K2, K3, K5, K9, ranks (append `nd` and use ../results/tables/nd for the non-degenerate rerun)
python -m bp.analyze_pairs ../results/raw ../results/tables            # K6
python -m bp.analyze_pairs_mdd ../results/tables                       # K6 minimal detectable pairwise-accuracy difference
python -m bp.analyze_ablation ../results/cells_abl ../results/tables/ablation_grid.csv   # K7
python -m bp.analyze_mechanism ../results/cells ../results/raw ../results/tables   # post-hoc mechanism tables (PREREG amendments 4, 5)
python -m bp.analyze_k2org ../results/cells ../results/raw ../results/tables       # K2 within benchmark, organisation bootstrap, rho2 and ratio
sh scripts/run_neyman.sh BENCH                                         # Tier 2 (post hoc): Neyman-type allocation raw tables -> results/raw_ney; reduce: bp.cells ... ney_ ; bp.analyze_ablation ... ney_grid.csv
python -m bp.build_release ../results/raw ../results/cells ../results/tables ../results/release    # files read by figtab-repo / paper-repo
```
Seeds: every (benchmark, fold) has the seed `sha256(benchmark|fold)`; subset draws are common random numbers for all random designs.
Source code map: `data.py` (loading, de-duplication, regimes), `methods.py` (estimators), `irt.py`, `run.py` (driver, nested tuning of the IRT configuration inside sources),
`rho2.py`, `ceiling.py`, `cells.py` (metrics and intervals), `boot.py` (organisation bootstrap), `analyze_*.py`, `build_release.py`.

## Table / figure -> script map
| Paper item (Outline) | Data file (release) | Script |
|---|---|---|
| Fig. 1, Table 1 (K0, K0b, K9) | `bootstrap_summary.csv`, `ceiling.csv` | `analyze_primary.py`, `analyze_account.py:ceilings` |
| Fig. 2a/b/c (K1, K2, K3) | `rho2_table.csv`, `diagnostic_*.csv`, `margin_curve.csv`, `bias_variance.csv` | `rho2.py`, `analyze_account.py` |
| Fig. 3 (K5, K6) | `coverage.csv`, `pairwise_by_gap.csv`, `pairwise_ranking.parquet` | `cells.py`, `analyze_account.py`, `analyze_pairs.py` |
| Mechanism (K3 shrinkage, bottom-tail, same-model contrast, items saved) | `mechanism_*.csv`, `family_contrasts.csv`, `bootstrap_summary.csv` (items-saved columns) | `analyze_mechanism.py`, `analyze_nested.py` |
| K2 within benchmark | `mechanism_k2_demeaned.csv`, `mechanism_k2_org_bootstrap.csv` | `analyze_mechanism.py`, `analyze_k2org.py` |
| Margin (scope of the corrected gain) | `mechanism_margin_*.csv` | `analyze_mechanism.py` |
| Margin, matched bins; ceiling check (post hoc) | `margin_matched_*.csv`, `ceiling_*.csv` | `analyze_margin_matched.py`, `analyze_rho2_unique.py` |
| Tier 2 (post hoc) | `neyman_allocation.csv` | `methods.py:neyman_*`, `run.py`, `analyze_ablation.py` |
| Table 2 (K7) | `ablation_grid.csv` | `analyze_ablation.py` |

## Resources of the full pipeline
All numbers are from one clean rerun of every raw table from the pinned data with the delivered scripts (`scripts/timed.py` around each step; `scripts/run_benchmark.sh`'s four steps as 28 separate one-CPU jobs, then the analysis as one job). Hardware: Intel Xeon Gold 6230 (2.10 GHz) hosts, CPU only, no GPU, shared with other jobs while these ran (so the wall-clock includes some contention; the CPU time is the steadier figure).

| step (per benchmark, 7 benchmarks) | CPU | memory (peak resident) | wall-clock per job, 1 CPU (min-max over the 7 benchmarks) | CPU time, sum over the 7 benchmarks |
|---|---|---|---|---|
| `main` (15 estimators, all regimes, 5 n, 100 draws; rho^2; K9 ceilings) | 1 | 2.1 GB | 11-72 min (mmlu_pro 72 min, bbh 36 min, the rest 11-22 min) | 3.0 h |
| `ablation` (K7 grid) | 1 | 1.3 GB | 9-11 min | 1.0 h |
| `controls` (thin_top, thin_rand; rho^2) | 1 | 1.3 GB | 5-17 min | 0.8 h |
| `neyman` (Tier 2, post hoc) | 1 | 0.7 GB | 2-4 min | 0.4 h |
| analysis (`scripts/run_analysis.sh`: cells -> tables -> release; one job) | 4 (CPU time 1870 s in 1157 s wall) | 4.4 GB | 19 min | 0.5 h |

Total: **5.6 CPU-hours** (5.1 h for the 28 raw-table steps, 0.5 h for the analysis); run as 28 parallel one-CPU jobs the raw tables take about 72 min (the slowest job, mmlu_pro `main`) and the analysis 19 min after them, i.e. about 1.5 h wall-clock on 28 CPUs; run one after the other on one CPU about 5.8 h plus 0.5 h. Peak memory of any job is 4.4 GB (the analysis; a first attempt with a smaller memory limit was killed, so allow 6 GB). Disk: the raw tables are 1.1 GB as parquet, the release files 0.6 GB.

## Reproducibility
The rerun above started from the pinned data and the committed code and wrote every raw table again; it was compared with the tables of the release (`scripts/compare_raw.py`, exact, then `scripts/compare_release.py` for the result files):

* **Bit for bit** (every row, every column): 11 of the 15 estimators in the main, ablation (K7 grid), control and Neyman runs (the random mean, the difference estimator, regression, post-stratification, stratified designs, PPI), the K9 ceilings, the K7 grid file `ablation_grid.csv` and the Neyman tables. The `rho2_*` tables agree to 1e-14.
* **Not bit for bit: the four estimators that fit an IRT model with PyTorch** (`anchor`, `tiny`, `irt_rand`, `irt_aipw`). Their fit depends on the threads and the floating-point reduction order, so a rerun gives slightly different fits. In the raw per-draw predictions the largest difference of a single prediction is 0.24 (score as a fraction, i.e. 24 points; it occurs for `tiny` on ifeval), and the 100-draw mean absolute error of a test model and design cell differs by at most 5.5% of its value (`anchor`, `thin_mmlu_pro`; `irt_rand` and `irt_aipw` at most 0.08%). 3% (`anchor`), 35% (`tiny`) and 66% (`irt_rand`, `irt_aipw`) of the cells differ in the last digits, but only about 2% of the `anchor`/`tiny` cells by more than 0.1 point; the mean absolute difference of a cell MAE is 0.025 points for `anchor` and `tiny` and below 0.0001 for the other two (`anchor` cells differ most on mmlu_pro: 1,505 of its 9,545 cells).
* **Effect on the released results**: all other estimators' rows are identical. At the headline cells (pooled, R1 top-10% and R0, n = 50 and 100) the ratio to the random mean changes by at most 0.013 for `anchor` and 0.0007 for the other IRT estimators (confidence limits by at most 0.015 and 0.002); the pooled regime and family contrasts by at most 0.07 and 0.03 (`regime_contrasts.csv`, `family_contrasts.csv`); the coverage by at most 0.013; the pairwise-ranking tables by at most 0.02. Of the 11,330 rows of `bootstrap_summary.csv`, 7 change their `verdict_margin_0.95` label, all of them `anchor` or `tiny` rows: mmlu_pro at n = 25 (R1 top-10%, and the bottom-decile block twice), mmlu_pro n = 100 and pooled n = 200 in the mid-block control. None is a pooled R1/R0 verdict at n = 50 or 100. The released files are those of the original run; the rerun's files are not released.
* To reproduce the released IRT numbers exactly, use the same host class and the default `BP_THREADS = 2`; a rerun on other hardware gives the deviations above.

# code/: analysis code of the study

Predicting a new model's benchmark score from a few items and the item-level results of source models (Open LLM Leaderboard v2, 7 benchmarks; 15 estimators; regimes R0-R3 and source-count controls).
This directory is the delivered copy of the analysis repository `world/experiment-repo` (release `data-v0.3`); every path below is relative to `code/`.

| path | content |
|---|---|
| `src/bp/` | the package: `data.py` (loading, de-duplication, regimes), `methods.py` (estimators), `irt.py`, `run.py` (driver), `rho2.py`, `ceiling.py`, `cells.py`, `boot.py`, `analyze_*.py`, `build_release.py` |
| `scripts/` | shell drivers for every step (below), `timed.py` (wall-clock/CPU/memory wrapper), `compare_raw.py` (exact comparison of two runs) |
| `PREREG.md` | the pre-specification and its dated amendments (post-hoc analyses are labelled there) |
| `MANIFEST.md` | what each released result file is, on which data, with which settings |
| `results_release/` | the 41 headline CSVs of release `data-v0.3` (Git LFS); the full release (per-draw predictions, cell metrics, the raw tables) is the experiment-repo release `data-v0.3` |

## Environment
Python 3.11.2; numpy 2.4.6, pandas 3.0.6, scipy 1.17.1, scikit-learn 1.9.1 (isotonic regression), pyarrow 26.0.0, joblib 1.6.0, PyTorch 2.14.1 (CPU; the IRT models are fitted with it, `BP_THREADS`, default 2 threads).
Run on Intel Xeon Gold 6230 hosts, CPU only (no GPU); the jobs below each had 1 CPU and 3.5-6 GB, the analysis job 4 CPUs and 12 GB.

## Data
`sh scripts/get_data.sh` fetches the 13 score matrices, the model-name lists and `SHA256SUMS` (written after the download; the checksums of the data used are recorded in the release) from the pinned commit
`55faff496947789f94e6b5908c77cbc3e84f81ad` of `socialfoundations/benchmark-prediction`: **data files only**; its code and paper were not opened. Default location `/hutian/data_raw`, override with `BP_DATA`.
Only the 7 Open LLM Leaderboard matrices are analysed (the HELM matrices are not run; see `PREREG.md`).

## Reproduce (from `code/`)
```
sh scripts/get_data.sh
for B in arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math; do sh scripts/run_benchmark.sh $B; done   # raw tables, 28 independent steps (below); the benchmarks and steps can run in parallel
sh scripts/run_analysis.sh                                                                                    # raw tables -> cells -> tables -> results/release
```
`scripts/run_benchmark.sh BENCH` runs, in order:

| step | script | what it computes | writes (`results/raw/`) |
|---|---|---|---|
| main | `run_main.sh BENCH` | 15 estimators x regimes R1 (top 5/10/20%), R0 (10-fold random), R2 (ten rank blocks), R3 (organisation hold-out) x n in {10,25,50,100,200} x 100 draws (`bp.run`); rho^2 per test model (`bp.rho2`); K9 fixed-subset ceilings (`bp.ceiling`) | `BENCH.parquet`, `rho2_BENCH.parquet`, `ceil_BENCH.parquet` |
| ablation | `run_ablation.sh BENCH` | K7 grid: design x covariate x strata x smoothing, regimes R1 top-10% and R0, n in {25,...,200}, 100 draws | `abl_BENCH.parquet` |
| controls | `run_controls.sh BENCH BENCH thin_top,thin_rand` | all estimators with half the sources: `thin_top` (top-10% test models, weakest 50% of the others as sources) and `thin_rand` (R0 test sets, a random half of the rest); rho^2 | `thin_BENCH.parquet`, `rho2_thin_BENCH.parquet` |
| neyman | `run_neyman.sh BENCH` | Tier 2 (post hoc, PREREG amendment 5): Neyman-type allocation fitted on the sources only, regimes R1 top-10% and R0 | `results/raw_ney/ney_BENCH.parquet` |

`scripts/run_analysis.sh` runs the analysis in this order (each line is one `python -m bp.<module>` call): `cells` (per-cell metrics, ranks; also for the ablation and Neyman runs), `analyze_primary` (K0/K0b), `analyze_account` (K1, K2, K3, K5, K9, ranks; also on the non-degenerate models: `tables/nd`), `analyze_nested` (headline nested bootstrap, B = 2000), `analyze_pairs`, `analyze_pairs_mdd` (K6), `analyze_ablation` (K7), `analyze_mechanism`, `analyze_k2org`, `analyze_margin_matched`, `analyze_rho2_unique` (post hoc, PREREG amendments 4-6), `build_release` (assembles the released files with their `#` header lines).

## Which script writes which result file (files of `results/release/`, copied here to `results_release/`)
| result file(s) | written by | from |
|---|---|---|
| `data_inventory.csv`, `cell_metrics.parquet`, `per_draw_predictions/*.parquet`, `bootstrap_summary.csv`, `bootstrap_summary_by_subset.csv` | `build_release.py` (CIs from `analyze_nested.py: paired_vs_random.csv`) | raw main + controls tables |
| `regime_contrasts*.csv`, `family_contrasts*.csv`, `coverage*.csv`, `signed_bias*.csv` | `analyze_nested.py` (`coverage*.csv` also `analyze_account.py`: widths), via `build_release.py` | raw main + controls |
| `rho2_table.csv`, `rho2_by_cell.csv`, `account_summary*.csv`, `diagnostic_*.csv`, `bias_variance*.csv`, `margin_curve*.csv`, `rank_metrics*.csv` | `analyze_account.py` (K1, K2, K3, ranks), via `build_release.py` | `rho2_*.parquet`, cells |
| `ceiling.csv`, `ceiling_predictor*.csv` | `analyze_account.py` (K9), from `ceil_*.parquet` (`ceiling.py`) | |
| `pairwise_ranking.parquet`, `pairwise_by_gap.csv`, `pairwise_mdd.csv` | `analyze_pairs.py`, `analyze_pairs_mdd.py` | raw main |
| `ablation_grid*.csv` | `analyze_ablation.py` | `abl_*.parquet` |
| `neyman_allocation*.csv` | `analyze_ablation.py` (`ney_` prefix) | `raw_ney/ney_*.parquet` |
| `mechanism_*.csv` | `analyze_mechanism.py`, `analyze_k2org.py` (`mechanism_k2_org_bootstrap.csv`) | raw main + controls, cells |
| `margin_matched_*.csv` | `analyze_margin_matched.py` | raw main + controls |
| `ceiling_models.csv`, `ceiling_by_regime.csv`, `ceiling_paired_thin_top.csv` | `analyze_rho2_unique.py` | raw main + controls, `rho2_*` |

Paper figure/table to file: `README.md` of the experiment-repo, and the figure scripts of `figtab-repo`, which read these files.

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

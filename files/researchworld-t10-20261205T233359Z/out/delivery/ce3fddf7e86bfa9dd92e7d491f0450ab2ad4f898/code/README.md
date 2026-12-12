# CalPPI: analysis code, results and reproduction notes

Code for the experiments of the paper (calibrated-score prediction-powered inference, CalPPI, against PPI, PPI++ and a richer-linear-control PPI++ called A*).
Layout (in the delivered paper repository): `code/analysis/calppi/` (library), `code/analysis/experiments/` (drivers), `code/analysis/tests/`, `results/` (all result files, column legend in `results/README.md`), figure/table scripts in `code/figtab/` (they read `results/`).

## Environment
Python 3.11, packages pinned in `requirements.txt` (`ppi-python==0.2.3` from PyPI, `numba`, `numpy`, `scipy`, `pandas`, `scikit-learn`, `folktables==0.0.12`, `gdown`). `pip install -r requirements.txt`. No GPU. Every job ran with `OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1`; the first call of each process compiles the numba kernels (about 20 s, cached afterwards).
Paths: data and caches are under `$CALPPI_DATA_ROOT` (default `./data`); results are written to `$CALPPI_RESULTS` (default `results/` next to `code/`).

## Data (all public; none is stored in the repository)
* Nine example sets of `ppi-python`: `python3 code/analysis/experiments/fetch_data.py` (also builds the two added pools; downloads with `gdown` through `ppi_py.datasets.load_dataset`: galaxies, forest, alphafold, gene_expression, census_income, census_healthcare, census_education, plankton, ballots). The package states no licence for these `.npz` files.
* California Housing: `sklearn.datasets.fetch_california_housing` (downloaded on first use).
* ACS PUMS 2019 1-Year, California, via `folktables==0.0.12` (about 68 MB from census.gov, downloaded on first use).
* Frozen predictors for the last two (built on first use and cached): a `HistGradientBoostingRegressor` trained on a disjoint random split (California Housing: 5,000 rows; ACS income: 20,000 rows, ACSIncome features with `RELP` -> `RELSHIPP`, target `PINCP`). The resampling pool is the remainder (15,640 / 177,193 rows). The predictor is never refitted and sees no row of any L or U draw.

## Protocol
One repetition draws L (n rows) and U (N rows) disjointly without replacement from the pool; truth = pool value (mean; quantile = inverse-CDF definition on the pool); synthetic sources have exact truth. All arms are evaluated on the same draw. n+N <= 20% of the pool for real pools.
Seeds: repetition `r` of a cell uses `np.random.default_rng([seed, sha256(source|n|N)[:8], r])`, `seed = 0`; a cell is run in chunks of 250 repetitions with disjoint repetition indices, so the result is the same as one long run.

## What the code computes (method facts, from the functions named)
* `calppi/kernels.py:cross_stats`: K = 5 folds of L, assigned by a random permutation (`fold = permutation(n) % 5`, `estimators.sort_and_stats`). For fold k the control h_{-k} is fitted on the other four folds: pool-adjacent-violators isotonic regression of Y (mean) or of 1{Y <= t} (CDF value, for each t of an 800-point grid) on the score f, ties in f merged into one point with weight their count, fit interpolated linearly between the distinct f values and constant outside. Direction: nondecreasing for the mean if corr(Y, f) on L is >= 0 (nonincreasing otherwise); for 1{Y <= t} the opposite. Labeled point i uses h_{-k(i)}(f_i); an unlabeled point uses the average over the five fold fits.
* `calppi/estimators.py:combine`: estimate = mean_L(psi) - lambda' (cbar_L - cbar_U) with control vector c = (h(f), f) for the mean, (h_t(f), 1{f <= t}) for a CDF value; lambda minimises the plug-in variance Var_L(psi - lambda'c)/n + lambda' Var_U(c) lambda / N (solved from the labeled covariance plus (n/N) times the unlabeled covariance, ridge 1e-10 relative; **not clipped**). PPI = lambda fixed at 1 on f; PPI++ = tuned lambda on f (or 1{f<=t}); classical = no control. Standard error = sqrt of the plug-in variance at that lambda (sample variances with n-1 and N-1).
* Mean interval: estimate +- 1.96 se. The `coverage_t` column of `results/cells.csv` is the same estimate with the t(n-1) quantile (reference only).
* Quantile interval (`estimators.crossing_ci`): evaluate the CDF estimate and se on the 800-point grid (`sim.make_grid`: 400 quantiles of Y on L, 398 quantiles of the pooled score, plus two points half a range beyond the extremes of Y on L; duplicates removed), accept t with |F_hat(t) - q| <= c se(t) (c = 1.96 for the reported interval; eight values of c from 1.28 to 3.0 are stored for the matched-coverage diagnostic), and report the hull (smallest and largest accepted grid point, ends linearly interpolated). If nothing is accepted the closest grid point is returned. The primary rule (`_rn` arms): F_hat sorted into a nondecreasing function and Var(psi) in the plug-in variance replaced by q(1-q) (the other terms keep their plug-in values); `_r`: sorted only; no suffix: plain.
* Levels used (`pools.PoolSource.q_valid`): the pool quantile must not sit on an atom of mass above 1% (`tol = 0.01`). census_income q = 0.25 (12.5% of the pool at Y = 0) and every census_education level are excluded.
* A* (`estimators.astar`): PPI++ with a vector linear control b(f) = [z, z^2, 1{f <= k_1}, ..., 1{f <= k_9}] (z = standardised score, k_j the nine deciles of the pooled score) and, for CDF values, 1{f <= t}; lambda from the same plug-in variance, no cross-fitting; the null-variance version replaces Var(psi) by q(1-q).
* `strat_ppi`: post-stratified PPI, 10 equal-count strata of the pooled score, stratum shares from U. `calppi_bin`: the cross-fitted h is the mean of Y (or CDF) in 20 equal-count bins of the pooled score instead of the isotonic fit.
* Package arms: `ppi_py.ppi_mean_ci` (alpha = 0.05, `lam=1` and tuned with lambda clipped to [0, 1]). The quantile PPI baseline is our implementation of PPI quantile inversion (validated against `ppi_quantile_ci`, `results/validate_vs_package.csv`).
* Matched-coverage widths (`matched_cov_width`): oracle-calibrated diagnostic (uses the truth); never a headline number.

## Pipeline (command -> output)
Run from the repository root of the delivered tree; `P` = number of parallel processes. Expected run time on one core is given where the step is long.
1. `python3 code/analysis/experiments/e2_floor.py` -> `results/e2_floor.csv`, `results/floor_mean_pool.csv` (pool r^2, eta^2 and floor ratios for the mean, 9 sets; ~3 min).
2. `python3 code/analysis/experiments/oracle_quantile.py` -> `results/oracle_quantile.csv` (pool functionals for CDF values/quantiles).
3. `python3 code/analysis/tests/validate_vs_package.py` -> `results/validate_vs_package*.csv` (~5 min).
4. `python3 code/analysis/experiments/e0_timing.py <source> <n> <N> <reps>` -> `results/e0_timing.csv` (timing of one repetition, all arms).
5. Main grid: `python3 code/analysis/experiments/grid.py > code/analysis/experiments/cells.txt` (already committed), then `code/analysis/experiments/run_all.sh code/analysis/experiments/cells.txt P` -> raw per-repetition cell files `results/cells/*.npz` (not in the repository: 543 files, 974 MB; they are the release `grid-v3c-per-repetition` of the experiment repository, `calppi_cells_per_repetition.tar` with `SHA256SUMS` and `grid_progress.log`; unpack it into `results/cells/`). Each file holds, for one chunk of repetitions of one (source, n, N): `mean_est`, `mean_se` (repetition x 26 arms), `q_lo`, `q_hi` (repetition x arm x 11 quantile levels x 8 confidence levels), `q_clip`, `pkg_mean` and a JSON `meta` (arms, levels, truth, seed, timing). Final totals of the finished grid: 543 chunk files, 118 (source, n, N) settings, 22 sources, 297,000 repetitions (one repetition = one draw of L and U, all arms), 36.7 hours of single-thread process time summed over the chunks (measured on a shared host, so above the planning figure of 16 CPU-hours). Per-repetition cost: about 1.6 s at n >= 1000 and 0.3 s at n = 200 for the 26 arms and the quantile levels, 0.01 s for the mean only (planning figures from `e0_timing.py`; the measured totals above are the final ones).
6. `python3 code/analysis/experiments/make_results.py` -> `results/cells.csv`, `paired.csv`, `nstar.csv`, `gap_estimate.csv` (~1 min per 100 cells); then `python3 code/analysis/experiments/make_floor.py` -> `results/floor.csv`.
7. E9 (X beyond f): `xargs -L 1 python3 code/analysis/experiments/e9_relax_X.py < code/analysis/experiments/e9_cells.txt` -> `results/e9_*.csv`.
8. K/B ablation: `xargs -L 1 python3 code/analysis/experiments/ablate_KB.py < code/analysis/experiments/ablKB_cells.txt` -> `results/ablKB/`.
9. `python3 code/analysis/experiments/make_ablKB.py` -> `results/ablKB.csv` (K/B ablation summary; quantile levels 0.1, 0.5, 0.9, the levels present in every file).
10. `python3 code/analysis/experiments/make_se_calibration.py` -> `results/se_calibration.csv` (reported se / realised sd of each mean arm).
`experiments/pilot_v2/` holds the aggregation scripts of the first (pilot) grid; they are not part of the final pipeline.
11. `python3 code/analysis/experiments/make_matched.py` -> `results/matched_astar_vs_calppi.csv` (oracle-calibrated matched-coverage widths, A* vs CalPPI; diagnostic).
12. Se diagnostic: `python3 code/analysis/experiments/diag_se_plankton.py <source> <n> <N> <reps>` -> `results/diag_se.csv` (reported se / SD of CalPPI at K = 2, 5, 20 and with a ridge on the lambda system; we ran plankton_noshift n = 100, 200, 1000 at N = 10000 and gene_expression n = 100 at N = 5000, 1500 repetitions).
13. E11 for quantiles: `python3 code/analysis/experiments/e11_quantile.py 500` -> `results/e11_quantile.csv` (L-only estimate of the floor ratio vs the realised CalPPI/PPI++ width ratio; redraws the grid's repetitions).
    E11 failure-rule check (experiment-repo#12): `python3 code/analysis/experiments/e11_check.py 1000` -> `results/e11_check.csv`, `results/e11_check_cells.csv`; the rerun that writes the per-draw estimates is `E11_PROCS=3 e11_quantile.py 500` (`experiments/e11_job.sh`), `-> results/e11_quantile_perdraw.csv`.
14. A* with small-sample-valid intervals: `code/analysis/experiments/astar_valid_jobs.sh A|B` (calls `astar_valid.py <source> <n> <N> <reps> mean|both`) -> `results/astar_valid.csv`; `python3 code/analysis/experiments/astar_valid_adjusted.py` -> `results/astar_valid_adjusted.csv` (coverage-scaled width ratio).
15. E12 (exploratory, semi-synthetic score transforms): `python3 code/analysis/experiments/e12_scale.py` -> `results/e12_scale.csv` (floor under T(f)); `code/analysis/experiments/e12_jobs.sh`, `e12_jobs2.sh` (call `e12_sim.py`; forest runs at n = 200, N = 1300 because its pool has 1596 rows) -> `results/e12_sim.csv`.

16. E2 unclipped floor (experiment-repo#13): `experiments/e2_floor_unclipped_jobs.sh <set>...` (calls `e2_floor_unclipped.py <set>`, parts in `results/e2_unclipped_parts/`), then `python3 code/analysis/experiments/e2_floor_unclipped.py` with no argument merges the parts -> `results/e2_floor_unclipped.csv` (paired pool-bootstrap interval of eta^2 - r^2 without clipping, unclipped floor ratio, upper limit on the gap and zero-gap resolution at kappa = 1 and kappa = N/(n+N), n = 200, N = 2000).

## Map: paper output -> result file(s) -> script
Keyed by output file name (the scripts of `code/figtab/` write `paper/figures/*.pdf` and `paper/tables/*.tex`); the number in the PDF is a note and moves when items are added (it is the one of the delivered PDF at the time of writing).
| output (PDF number) | result file(s) | script of `code/figtab/` |
|---|---|---|
| `fig1_mean_floor.pdf` (Fig 1, mean floor vs PPI++, 9 sets) | `floor.csv` (mean rows); `e2_floor_unclipped.csv` for the unclipped gap and its upper limit | `fig1_mean_floor.py` |
| `fig3_quantile_headroom.pdf` (Fig 2, quantile width ratios, body) | `paired.csv`, `cells.csv` | `fig3_quantile_headroom.py` |
| `fig2_theory_vs_sim.pdf` (Fig 3, theory vs simulation) | `floor.csv` | `fig2_theory_vs_sim.py` |
| `tab2_widths.tex` (Table 1, widths) | `cells.csv`, `paired.csv` | `tables.py` (`tab2_widths`) |
| `tab1_coverage.tex` (Table 2, coverage) | `cells.csv` | `tables.py` (`tab1_coverage`) |
| data-set table (Table 3) | pool sizes in `results/README.md` | typeset by hand |
| `tabA_oracle.tex` (Table 4, oracle matched coverage) | `cells.csv`, `matched_astar_vs_calppi.csv` | `tables.py` (`tabA_oracle`) |
| `tabA_ablation.tex` (Table 5, K/B ablation) | `ablKB.csv`, `cells.csv` | `tables.py` (`tabA_ablation`) |
| `tabA_cells.tex` (Table 6, per-cell) | `cells.csv` | `tables.py` (`tabA_cells`) |
| `tabA_e12.tex` (Table 7, E12 score transforms) | `e12_sim.csv`, `e12_scale.csv` | `tables.py` (`tabA_e12`) |
| `fig4_crossover.pdf` (Fig 4, n-dependence, n*) | `paired.csv`, `cells.csv`, `nstar.csv` | `fig4_crossover.py` |
| `figA_e11.pdf` (Fig 5, E11) | `e11_check_cells.csv`, `e11_quantile.csv`, `e11_check.csv` | `figA_e11.py` |
| text of the se appendix | `se_calibration.csv`, `diag_se.csv` | `make_se_calibration.py`, `diag_se_plankton.py` |
| text of the A* appendix | `astar_valid.csv` | `astar_valid.py` |
| package comparison | `validate_vs_package.csv` | `tests/validate_vs_package.py` |
| E9, E0 | `e9_*.csv`, `e0_timing.csv` | `e9_relax_X.py`, `e0_timing.py` |
All result files are under `results/` (column legend in `results/README.md`); the experiment scripts that write them are listed in the pipeline above.

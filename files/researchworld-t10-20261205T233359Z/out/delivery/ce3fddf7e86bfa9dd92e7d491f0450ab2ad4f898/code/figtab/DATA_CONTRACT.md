# Data the figures and tables read (figtab-repo ← experiment-repo)

Figure scripts (`code/figtab/`) read experiment-repo's `results/`: tidy CSV/Parquet files (one row per result, never pre-plotted). Column names below are what the generators expect;
if analysis already has another layout, tell us and the generators adapt. No script invents or fills a number: a missing file means the figure is not produced.

## `cells.csv` — one row per (dataset, estimand, n, N, method) cell, aggregated over repetitions (E1, E5, E6, E7, E8; Fig 3, 4; Tables 1-3)
dataset, estimand (mean | cdf | quantile | ols | logit), q_or_t (quantile level or threshold, blank for mean), n, N, method (classical, ppi, ppi++, ppi++_pooled, calppi_*, package_ppi, package_ppi++, strat_ppi, crossppi_1d, ...), K (folds, blank if none),
interval (z | t | boot | inversion), n_reps, coverage, coverage_mcse, mean_width, width_se, interval_score, truth, truth_source (pool | synthetic), pool_fraction, matched_cov_width (width at nominal level recalibrated to hit 95%), matched_cov_level.

## `paired.csv` — paired width ratios on the same draws (Fig 3, 4)
same keys as cells + `ref_method`, `ratio_mean` (mean of per-draw width_method/width_ref), `ratio_lo`, `ratio_hi` (CI over reps), `n_reps`.

## `floor.csv` — floor vs PPI++ variance (E2, E3, E4; Fig 1, 2)
dataset (real or synthetic scenario id), n, N (N = inf allowed), var_ppi, var_ppipp, var_floor, calib_part, pool_part (split of the gap, defined by analysis), ratio_total (= sqrt(var_floor/var_ppipp)), ratio_lo, ratio_hi (CI from L resamples), predicted_ratio / simulated_ratio (+CI) for E3, nonlinearity index (as defined by analysis, with its definition in the file header), n_over_N.

## per-rep file `reps.parquet` (only needed for the appendix and for any claim the cells do not carry)
cell keys + rep, seed, lo, hi, estimate, covered.

Every file ships with a `README` line giving: what data/part of it was used, settings, how truth is defined, code revision, seeds.

## Added after Outline rev 2 (primary comparison, §5.0)
- `cells.csv`: coverage with its MC interval bounds (`cov_lo`, `cov_hi`), `interval_score`, `is_primary` (cell belongs to the pre-specified primary family), `pool_fraction` (n+N over pool), and `method` includes `A_star` (richer-linear-control PPI++). `matched_cov_width` is plotted only as a column/marker labelled "oracle-calibrated (diagnostic)", never as the headline width.
- `paired.csv`: ratios for both contrasts, `ref_method` in {package_ppi++ (quantile: own PPI++ quantile), A_star}; CIs `ratio_lo/hi` unadjusted and `ratio_lo_adj/hi_adj` (Holm or simultaneous) for primary cells; `status` in {run, not_run} so unfinished cells show as "not run".
- `nstar.csv` (E6): estimand, dataset, ref_method, n_star, n_star_lo, n_star_hi (bootstrap over reps; blank if no crossing on the grid).
- `gap_estimate.csv` (E11): dataset, n, estimated_gap_from_L (+CI), realised_width_ratio (+CI).
- E3 / `floor.csv`: dataset and scenario flags `real` | `synthetic` (truth exact).

## Outline rev 3 note
No separate pooling gap at tuned lambda: the PPI++-to-floor gap is the calibration gap only, as a function of kappa = N/(n+N). `floor.csv`: `pool_part` is dropped (leave blank); add `kappa`. Fig 1 shows the calibration gap per dataset at its primary cell; Fig 2 shows its kappa-dependence.

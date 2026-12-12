# results/ schema

* `raw/<grid>.parquet` — one row per replicate. Columns: `tau` (exact GATE of that replicate's realised potential outcomes),
  estimator columns (`DM`, `REG-L`, `REG-Lc`, `REG-Q`, `REG-G`, `REG-O`, `REG-GBM`, `REG-GCN`, `HT`, `HAJEK`, `HAJEK-r<delta>`, `STAG-*`, `REPEAT-REG`),
  `<REG>_biaspred` (exact finite-d projection bias on that replicate's graph, design-only Monte Carlo, independent seeds),
  `<REG>_L` (corner leverage D' Sigma^-1 D; Var_iid = sigma^2 L / n), `<REG>_se` (network-robust sandwich, closed 2-hop dependence)
  and `<REG>_se_iid`, `HT_var_exact` (exact design variance of HT given the realised potential outcomes; HT is unbiased so this is its MSE),
  graph statistics (`n_eff`, `d_mean`, `d_hm`, `d_med`, `d_cv`, `m_sqrt`=mean 1/sqrt(d)), design statistics (`rho`, `d_eff`, ...), cell parameters (`graph.*`, `out.*`, `design.*`, `tag`, `stag.T`).
  Diagnostics (grid e7): `d1`, `d1q`, `d2`, `d3_B`, `d3_c2`, `d3_se2`, `boot_lo/hi`, `bboot_lo/hi`, `sd_y`, `gscale`.
  C6 analysis (`scripts/analyze_c6.py`): `summary/c6_rank.csv` (Spearman score vs bias/error), `c6_flag.csv` (precision/recall/AUC), `c6_auc_by_mech.csv`, `c6_cover.csv` (coverage, width by regime/mechanism), `c6_cover_cells.csv` (per-cell scores and coverage), `c6_B_vs_bias.csv`.
* `summary/<grid>.csv` — one row per (cell, estimator): `bias`, `bias_se`, `sd`, `rmse` with bootstrap 95% CI (`rmse_lo/hi`),
  `n_nan` (undefined replicates), `bias_pred`, `L`, `sd_iid_pred` = sqrt(sigma_tot^2 mean(L/n)), `se_sandwich`, `se_iid`, `cov_sandwich`, `cov_iid` (95% intervals),
  `HT-exact` rows hold sqrt(mean exact HT variance) in `rmse`.
* Normalisation: divide by `|beta|+|gamma|` (=2 in every grid unless `out.beta/gamma` differs), never by |tau|.
* `HAJEK*`: when no unit is exposed in an arm, that arm's mean falls back to the plain arm mean (documented deviation; those replicates behave like DM).
* Replicate unit: synthetic graphs redraw graph + frozen heterogeneity + noise + assignment; `stanford3`, `egofb` fix the graph (`q`<1: fixed thinned copy).

## tidy (data contract of experiment-repo#2) — `python3 scripts/export_tidy.py`
Built only from `summary/*.csv` and `raw/*.parquet`; re-run after any grid finishes. `grid` + `cell_id` identify a cell (`cell_id` = grid + SHA-1 prefix of the cell configuration, identical in both files).
* `tidy/cell_metrics.parquet` — one row per (grid, cell, estimator). Keys: `graph_family`, `n` (mean effective n), `d_mean`, `d_harm`, `design` (bernoulli/gcr), `p`, `cluster_scale` (GCR resolution), `rho`, `d_eff`,
  `mechanism` (linear, concave, convex, threshold, contagion, 2hop-linear, 2hop-convex, count, het-direct, het-indirect), `kappa`, `range` (2-hop weight w2), `gamma`, `sigma_idio`, `sigma_alpha` (frozen unit heterogeneity), `noise_regime` (0 / >0),
  `Z1`, `Z0` (from the mean degree / d_eff and p; `Z1_hm`, `Z0_hm` with the harmonic-mean degree), `graph_q` (edge-thinning of the fixed real graphs), `stag_T`; `estimator` (DM, REG-L, REG-Lcount, REG-Q, REG-G, REG-O, REG-ML-boost, REG-ML-GCN, HT, HT-exact, Hajek, Hajek-delta<δ>, STAG, STAG-direct, REG-L-repeated), `n_rep`, `n_nan`.
  Metrics: `bias`, `sd`, `rmse` with `_lo/_hi` (bias: ±1.96 MC-SE; rmse: bootstrap 95%; sd: normal-theory ±1.96 sd/√(2(R−1)), not kurtosis-corrected), `scale`, `rmse_norm`, `bias_norm` (+CI), `tau` (exact GATE, mean over replicates).
  `sd_assign_only` is filled only in grid `e10` (graph, heterogeneity, noise frozen per cell, assignment redrawn; there `sd` = `sd_assign_only`); NaN elsewhere — pair a cell with its e10 twin by configuration, not by id.
  Predictions: `L`, `var_iid_pred` (σ_tot² L/n), `var_sandwich_pred` (mean squared sandwich SE), `bias_proj_pred` (+`_se`, spread over replicate graphs; design Monte-Carlo noise excluded). Coverage: `cover_<interval>` (+`_lo/_hi` Wilson 95%) and `width_<interval>` for interval ∈ iid, sandwich, bootstrap, blockboot, biasaware (grid e7) and hc2, hc3, crve, sand2, sand2hc, rerand, rerandG (grids e9, e10); `se_mean_*`; `ball2`, `n_indep` (e9, e10).
* `tidy/replicates.parquet` — one row per (grid, cell, estimator, replicate) for grids `e3c` (paired regression vs Hájek/HT on identical draws), `e7` (diagnostic) and, once finished, `e6`. `tau_hat`, `tau`; e7 REG-L/REG-Q rows add `diag_extrap` (D1; REG-Q rows: the REG-Q audit), `diag_spread` (D2), `diag_curv` (D3 bound B), `leverage_se_iid`, `se_sandwich`, `lo_/hi_` for sandwich, bootstrap, blockboot, biasaware (REG-L only). Definitions: `PREREG.md`.
* Not in the tidy files: `fig1_corner.parquet` (already long format, see above) and `provenance.json` (command, seeds, versions, `cells_requested` / `cells_run` / `not_run` per raw file).

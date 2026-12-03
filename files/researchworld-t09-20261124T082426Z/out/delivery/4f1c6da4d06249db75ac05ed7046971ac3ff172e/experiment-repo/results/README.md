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

## tidy/ — long-format tables for the figure scripts (`python scripts/make_tidy.py`; built from `summary/` and `raw/e7`, nothing refitted)
* `tidy/cell_metrics.parquet` — one row per (grid, cell, estimator); `cell_id` = `<grid>/<hash of the cell parameters>`.
  Keys: `graph_family` (er/sbm/ba/ws/egofb/stanford3), `n` (mean n of the largest component), `n_graph` (requested), `d_mean`, `d_harm`, `design` (bernoulli/gcr/stag), `p`, `cluster_scale` (Louvain resolution, GCR only),
  `rho`, `d_eff`, `mechanism`, `kappa`, `range` (2-hop weight), `gamma`, `sigma_idio`, `sigma_alpha` (frozen unit heterogeneity), `noise_regime` (0 iff sigma_idio = sigma_alpha = 0), `Z1`, `Z0` (from d_eff, p; `_harm` from d_harm), `estimator`, `n_rep`, `n_nan`, `stag_T`, `sbm_mu`, `ws_rewire`, `thin_q`, `graph_obs_err` (grid e11 only: fraction of the analyst's observed edges that are wrong), `theta` (step location; set when the cell fixes it), `beta` (direct effect; grid e13 only, with `gamma`), `lam` (z × g interaction; grid e14 only).
  Metrics: `bias`, `sd`, `rmse` each with `_lo/_hi` (bias: ±1.96 MC s.e.; sd: chi-square interval; rmse: bootstrap), `sd_assign_only` (grid e10 only: assignment is the only randomness), `scale` (|beta|+|gamma|), `rmse_norm`, `bias_norm` (+CIs), `tau` (exact GATE, mean over replicates).
  Predictions (REG-* rows): `L`, `var_iid_pred` (sigma_tot^2 mean(L/n)), `var_sandwich_pred` (mean squared network-robust s.e.), `bias_proj_pred` (+`_se`, spread over replicate graphs).
  Coverage: `cover_<interval>`, `_lo/_hi` (Wilson), `width_<interval>` for sandwich, iid (all REG), bootstrap, blockboot, biasaware (e7), hc2, hc3, sand2, sand2hc, crve, rerand, rerandG (e9, e10).
  Missing means "not computed for this row" (see `STATUS.md`), never zero.
* `tidy/replicates.parquet` — grid e7 only (the pre-registered evaluation grid): (cell, estimator in DM, REG-L/Q/G/O, rep) with `tau_hat`, `tau`, `diag_extrap` (D1 score; REG-L, REG-Q rows), `diag_curv` (D3 bound B), `diag_spread` (D2), `L`, `se_sandwich`, and `lo_/hi_` for sandwich, bootstrap, blockboot, biasaware. Replicate-level rows of the other grids are in `raw/` (wide).
* `tidy/not_run.csv` — cells requested by each grid and cells present.
* `fig1_corner.parquet` is long already (`kind` ∈ sample, fitted/true response on a grid, corners).

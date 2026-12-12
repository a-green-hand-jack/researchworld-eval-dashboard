# Result files the figure and table scripts read (asked of `experiment-repo`)

One tidy CSV per figure/table, one row per (setting x estimator) cell, committed in the analysis
repository (or its release) with the script that produced it. Scripts fail on a missing file or
column; they never fill a gap. Every file carries `R` (replications) and, for each reported
statistic, its Monte Carlo SE (`*_se`). Names below are what the figure scripts read; if the
analysis needs different names, say so in the request and the scripts follow.

Common columns: `graph` (er|ba|sbm|ws|rgg|stanford3|egofb), `n`, `mean_degree`, `harm_degree`
(1/m1), `p`, `design` (bernoulli|cluster|saturation), `g_form`, `estimator`, `noise_sd`, `R`,
`gate` (exact), `bias`, `bias_se`, `sd`, `sd_se`, `rmse`, `rmse_se`.

| Item | File | Extra columns / rows needed |
|---|---|---|
| Fig. 2 (C1) | `fig2_variance_law.csv` | linear truth, `estimator`=regression_fraction/regression_count; `L_formula` (finite-d), `rmse_theory`; sweep over mean_degree, n, p, graph in {er,ba,sbm}; `sandwich_rmse` optional |
| Fig. 3 (C2) | `fig3_bias_vs_p.csv` | quadratic g, graphs er, ba; `bias_theory_limit` (d->inf), `bias_theory_exact` (exact pooled-OLS limit on realised graph, per instance, averaged), `b` |
| Fig. 4 (C2) | `fig4_floor_vs_n.csv` | g_form in saturating/threshold/convex, `regime` (fixed_degree|growing_degree), n over >=1 decade |
| Fig. 5 (C3) | `fig5_map.csv` | `rmse_ratio_dim`, its SE (`rmse_ratio_dim_se`, paired), g_form, p (or `ratio_interf_direct`), rows for ht_hajek (with `full_exposure_share`) and both oracles |
| Fig. 6 (C4) | `fig6_design.csv` | `n_clusters`, `edge_cut_frac`, `saturation_sd`, design, `L_design` |
| Fig. 7 / Table 2 (C5) | `fig7_diagnostics.csv` | one row per setting: `L`, `var_emp`, `bias_emp`, `corner_disagreement`, `extrap_cv`, `indist_cv`, `coverage_iid_boot`, `coverage_block_boot`, `coverage_sandwich`, `width_*` |
| Table 1 | `table1_baseline.csv` | all estimators on the baseline configuration, plus `coverage`, `coverage_se`, `ci_width` |
| Table 3 | `table3_real.csv` | graph in stanford3/egofb, same columns as Table 1 |

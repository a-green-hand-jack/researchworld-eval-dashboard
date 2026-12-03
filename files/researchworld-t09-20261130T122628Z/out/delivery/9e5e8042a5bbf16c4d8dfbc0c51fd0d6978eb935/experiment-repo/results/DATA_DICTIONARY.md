# Data dictionary for `results/`

Every row of `results/tables/<exp>_cells.csv` is one **cell × estimator** (e05b: cell × estimator × degree group).
A **cell** = one graph, one design, one outcome mechanism (parameters fixed), noise level; *design-based error*: the graph and the
potential-outcome function are fixed in a cell, assignments and noise are redrawn `R` times (common random numbers: all estimators in a cell see the
same assignments and noise; the assignment stream depends only on (graph, design)). `<exp>_cells.meta.json` gives rows, R, the source commit and the data used.
Per-replicate estimates: `results/<exp>/part_<i>.npz`, array key `"<cell>|<estimator>|<k>"`, k in `tau, tau1, tau0, se_hc, se_cl`
(float32, length R, NaN = estimator undefined in that replicate; `tau = tau1 - tau0`, `tau1`, `tau0` are the all-treated / all-control estimates). e02 and e05b store none.
Pooled statistics with bootstrap intervals over graph configurations are in `results/summary/*.json` (written by `analysis/a0*.py`).

## Cell keys
| column | meaning |
|---|---|
| `exp`, `cell` | experiment id and index of the cell in its grid (`experiments/<exp>.py::make_cells`) |
| `graph_kind` | `er`, `sbm`, `ba`, `ws`, `stanford3` (Facebook100 Stanford3, largest component), `egofb` (SNAP ego-Facebook) |
| `graph_n`, `graph_d`, `graph_m`, `graph_k`, `graph_mu`, `graph_beta`, `graph_seed` | generator parameters requested: n; mean degree (er, sbm); BA edges per new node; WS ring degree / SBM blocks (`graph_k`); SBM fraction of edges between blocks; WS rewiring prob.; graph draw seed. `n` = nodes of the graph actually used (largest component) |
| `g_edges, g_mean_deg, g_harm_deg, g_max_deg, g_min_deg, g_clustering` | realised graph statistics; `g_harm_deg` = d_H = 1/mean(1/degree); clustering = transitivity |
| `design_type` | `bern` (iid Bernoulli(`design_p`)), `gcr` (graph cluster randomisation, each cluster treated w.p. 0.5), `sat` (randomised saturation: cluster-level p_c ~ U(0.1, 0.9), units Bernoulli(p_c)) |
| `design_clustering` | clustering for gcr/sat: `louvain`, `lpa` (label propagation), `random` (random equal-size clusters, `k`), `planted` (SBM blocks) |
| `mech_kind` | outcome mechanism (below); `mech_gamma` spillover strength γ; `mech_kappa` curvature κ (sat_frac); `mech_count_scale` c (sat_count); `mech_theta` threshold θ; `mech_sa` SD of the fixed unit baseline a_i |
| `sigma`, `rho` | SD of the iid noise; rho = weight of the neighbourhood-correlated component (0 = iid). Unit-variance-preserving: eps = σ(√(1−ρ) e + √ρ · closed-neighbourhood-sum(e')/√(1+d)) |
| `R`, `n_rep`, `n_def` | replicates drawn; replicates returned; replicates in which the estimator was defined (metrics use these) |
| `obs_type`, `obs_q`, `obs_r`, `obs_psi` (e06) | observed graph given to the estimators: absent = true graph; `delete` (each edge dropped w.p. q); `add` (r·m uniformly random edges added); `rewire` (ψ·m degree-preserving double swaps); `comm_add` (r·m edges added within Louvain communities) |

## Mechanisms (δ = 1 direct effect in all; E = exposures f = fraction of treated neighbours, s = count, f2 = two-hop fraction)
`null`: μ = a + z; `lin_frac`: + γ f; `lin_count`: + γ s/d̄; `sat_frac`: + γ tanh(κ f)/tanh κ; `sat_count`: + γ tanh(s/c); `threshold`: + γ 1[f ≥ θ];
`two_hop`: + γ(0.5 f + 0.5 f2); `hetero`: + γ w_i f, w_i ∝ d_i^−1/2 (mean 1); `market`: − γ z̄ (global treated share; no graph dependence).
y = μ(z) + ε, a_i ~ N(0, `mech_sa`²) fixed per graph/mechanism. The truth is exact: τ = mean_i μ_i(1) − mean_i μ_i(0) (`tau_true`; `tau1_true`, `tau0_true` the two means).

## Estimators (`estimator`)
`DM` difference in means. `Hajek1`, `Hajek75` Hájek-normalised exposure-IPW contrasts of fully exposed units (all neighbours / ≥ 75 % of neighbours share the unit's arm), exact exposure probabilities of the design; NaN when no unit is exposed.
`OLS_lin_f` OLS of y on (1, z, f), prediction at all-treated minus all-control ("Chin-linear", fraction form); `OLS_lin_s` same with s/d̄ (count form); `OLS_eng` (1, z, f, s/d̄, f2, d/d̄);
`OLS_poly3` (1, z, f, f², f³, z f, f2, f2²); `Ridge_eng`, `Ridge_poly3` ridge with leave-one-unit-out penalty from {1e-3…100}; `Oracle` OLS with the features of the true mechanism (e.g. tanh(κ f)); `Eich1` degree-1 pseudoinverse (Bernoulli only);
`e09` uses the same columns as e03 (estimators DM, OLS_lin_f, OLS_eng, Ridge_eng, OLS_poly3, Oracle; n in graph_n).
`e10` (GCR on ego-Facebook and Stanford3; graph_kind `egofb`/`stanford3`, graph_seed 0), `e11` (E3 synthetic cells, graph_seed 2 and 3) and `e12` (E4 grid, graph_seed 2 and 3) use the same columns as e03/e04 (e10 and e12: estimators DM, Hajek1, Hajek75, OLS_lin_f, OLS_eng, Oracle, Ridge_eng; design columns as in e04). The graph seed is part of the configuration key in `analysis/a16_graph_draws.py`.
`Lasso_pool` LassoCV over the engineered pool with interactions; `GBM_eng, RF_eng, GBM_raw, GCN, SAGE` (e07) learners with fixed tuning budget (see `gatesim/learners.py`). Under an observed graph (e06) all features/exposures are computed from the observed graph, the truth from the true graph.

## Metrics (over the `n_def` replicates; err = τ̂ − τ)
`bias` = mean(err); `sd` = SD(τ̂) (ddof 1); `rmse` = √mean(err²); `bias_se` = SD(err)/√n_def; `rmse_se` = delta-method MC SE of the RMSE;
`bias1`, `bias0`, `sd1`, `sd0` = bias/SD of τ̂₁ − τ₁ and τ̂₀ − τ₀ separately; `sign_ok` = P(sign τ̂ = sign τ) (absent when τ = 0);
`ysd` = mean over replicates of the across-unit SD of the realised outcomes; `scale` = max(|δ|, ysd) = max(1, ysd); **`relrmse` = rmse / scale**, `relrmse_se` = rmse_se / scale.
**`map_class`** (C3 rule, PREREG "Map classes"): `works` if relrmse ≤ 0.25 and sign_ok ≥ 0.90; `fails` if relrmse > 0.5 or sign_ok < 0.75; else `marginal` (sign criterion vacuous when τ = 0). Secondary, stricter: `accurate_prereg` = rmse ≤ 0.25 and |bias| ≤ 0.15; `sign_reliable` = sign_ok ≥ 0.95.
Intervals (95 %, normal): `cover_se_hc`, `width_se_hc` (HC1 sandwich), `cover_se_cl`, `width_se_cl` (cluster-robust CR1 over the design clusters, Louvain clusters under Bernoulli); `se_mean_*` = mean standard error.
e08 adds bootstrap intervals: `cover_boot_u`/`width_boot_u` (unit bootstrap of rows, "Chin-style", B per `meta`), `cover_boot_c`/`width_boot_c` (cluster-block bootstrap). Coverage = share of replicates whose interval contains τ; MC SE ≈ √(0.95·0.05/R).
`mean_lam` (ridge) / `mean_nsel` (lasso) average chosen penalty / number of selected features.
Design-only scores (no outcomes; computed from graph, design, mechanism features): `sc_L_lin_f`, `sc_L_eng` counterfactual leverage L = cᵀ(E[XᵀX]/n)⁻¹c with c = mean(x(1) − x(0)) (Var τ̂ = σ² L/n for iid noise); `sc_ext1`, `sc_ext0`, `sc_ext1_unit` standardised distance of the all-treated / all-control exposure from the design's mean exposure (pooled / per-unit).

## e05b (hubs; own R = 200 draws, not the E5 replicates)
Per cell × estimator ∈ {OLS_lin_f, OLS_lin_s, OLS_eng, Oracle} × `deg_group` ∈ {`top5` (5 % highest degree), `mid`, `bottom50`}: `pop_share` share of units; `bias_contrib` = (1/n) Σ_{i∈group} mean_r e_i with e_i = fitted counterfactual contrast of unit i minus its true contrast (sums over groups to `net_bias`);
`sqbias_share` = Σ_group ē_i² / Σ_all ē_i²; `var_share` = Σ_group mean_r w_i² / Σ_all mean_r w_i² with w_i the OLS influence weights (τ̂ = Σ w_i y_i): the group's share of the iid-noise variance; `tau_hat_mean`, `sd_tau_hat` of the check τ̂. Enrichment = share / `pop_share`.

## Added by `build_tables.py`
`gid` = graph-configuration cluster id (graph_* columns joined); cells with the same `gid` are not independent and are resampled together in every bootstrap interval.

`summary/e09_crossover.csv` (one row per graph × mechanism × γ × richer estimator vs OLS_lin_f): `status` (`observed` | `never` | `predicted_beyond_grid`), `n_cross_observed` (smallest grid n with RMSE below OLS_lin_f's, NaN if none), `n_star_model` (crossing of the two-term fits MSE = b² + c²/n, NaN if the floor is not smaller; for `observed` cells it is a consistency check), `floor_richer`/`floor_lin_f` (b), `sd_coef_*` (c, so SD ≈ c/√n), `floor_diff_z` ((b_l − b_r)/(SE_r + SE_l) of the bias at n = 32 000), `fit_err_*` (largest relative RMSE error of the fit on the grid), `logratio_n*`. `e09_crossover_summary.csv`: counts per estimator × mechanism.

## E13-E15 (added after E1-E12)

`e13`, `e15` use the e03 columns (estimators DM, OLS_lin_f, OLS_eng, Ridge_eng, OLS_poly3, Oracle; n in graph_n; E13: R = 400 at n = 64000 and 128000, sat_count c = 3, d = 10; E15: the E9 grid at d = 5 and d = 20, with `d` in `graph_d`). `e14` has estimators DM, OLS_lin_f, OLS_poly3, Oracle, GBM_eng, RF_eng, GBM_raw (R = 30, n = 2000, 8000, 32000). The `.npz` files hold per-replicate estimates (`<cell>|<estimator>|tau`, as in e03).

`summary/e13_prediction.csv` (graph, gamma, estimator, n): `pred_rmse_lin_f`, `pred_rmse_est` (two-term fits MSE = b^2 + v/n on the E9 grid n <= 32000 only, NNLS, weights 1/MSE), `pred_log_ratio` (0.5 log of the MSE ratio of the estimator to OLS_lin_f). `summary/e13_oos.csv` (written by `a17_oos.py`): one row per graph x gamma x n x estimator; `log_ratio`, `lo`, `hi` observed log RMSE ratio to OLS_lin_f with a 95 % percentile bootstrap over replicates (same replicate indices for both estimators, B = 2000); `rmse_*`, `bias_*`, `sd_*` at R replicates; `agrees` rule (c) of Outline r13. `summary/e13_sd_law.csv` (`a20_e13_followup.py`): one row per E9 / E13 sat_count cell for OLS_lin_f and Oracle; `d_H` = `g_harm_deg`, `sd_emp`, `sd_pred` = sqrt(sigma^2 + sa^2) sqrt((1 + d_H)/(n p (1 - p))), `ratio`, `lo`, `hi` (95 % bootstrap over replicates), `n_sd2` = n sd_emp^2, `abs_bias`. `e13_draw_corr.csv`: correlation of per-replicate errors between two E13 cells (`kind`: same graph and n with the other gamma, other graph, other n). `e13_floor_from_bias.csv`: the 24 rows of `e13_oos.csv` with predictions `pred_nnls` (committed), `pred_prim` (b = |bias| at n = 32000, v = mean n SD^2 over the E9 grid), `pred_rms` (b = RMS bias, n >= 8000), `pred_oracle0` (as prim, Oracle b = 0) and `agrees_*`, `diff_*` (rule (c)). `e13_terms.csv`: grid v and b against the E13 n SD^2 and |bias| per estimator and cell. `e13_oracle_bias_sqrt_n.csv`: Oracle |bias| sqrt(n) per (graph, n). `summary/c3_oos.json`: the primary-cell verdict (rule (a)), the OLS_eng 'never' check (rule (b)) and the agreeing-row counts.

`summary/e14_learners_by_n.csv`: one row per graph x mechanism x n x learner x reference (references OLS_lin_f, OLS_poly3 and, from experiment-repo#13, the Oracle); `log_ratio` = log(RMSE learner / RMSE reference) with a 95 % percentile bootstrap (`lo`, `hi`; replicates resampled independently per n). `e14_learner_slopes.csv`: `slope` of `log_ratio` against log n (three points), `slope_lo`, `slope_hi` percentile bootstrap (B = 2000), `first`/`last` the ratio at n = 2000/32000, `direction_in_graph` (falls | rises | undecided by the interval alone). `e14_learner_verdicts.csv`: `verdict` per mechanism x learner x reference: 'falls with n' only if the interval is below 0 in both ER and SBM, 'rises' only if above 0 in both, else 'undecided at this R'.

`summary/e15_crossover.csv`: the columns of `e09_crossover.csv` plus `d` and `poor_fit` (two-term fit error above 15 % at either estimator); `e15_linf_scaling.csv`: per d x graph x mechanism x gamma, log-log `slope_absbias`/`slope_sd` of OLS_lin_f's |bias| and SD against n and their values at n = 32000. `e15_prediction.csv`: the pre-written ordering prediction per mechanism x estimator (`predicted_vs_d10`; `blind` yes or partly = whether any output of that row had been read). `e15_vs_prediction.csv`: per ordering claim the position s(d) at d = 5, 10, 20 (the observed n, the model n*, or inf), `holds_weak`, `holds_strict`, `uses_poor_fit_nstar` (a position rests on a poor-fit n* or 'never': dropped in the headline count), `poor_fit_any` (poor fit at any d: the stricter drop).

`e13b/part_*.csv, .npz` (E13b, same columns as `e13/`): the E13 sat_count cell at n = 32000 with graph seeds 2 (ER and SBM, gamma in {1, -0.6}), 3 and 4 (gamma = 1); `graph_seed` is the seed. `summary/e13b_n32000.csv` (written by `a21_oracle_bias_theory.py`): Oracle and OLS_poly3 rows of E13b with `bias`, `bias_se`, `abs_bias`, `bias_sqrt_n` (`abs_bias` * sqrt(n)), `mc_se_sqrt_n`, `tail_p_half_normal` (two-sided tail probability of `bias_sqrt_n` under N(0, c0^2)), `sd`, `rmse`. `summary/e13_oracle_bias_theory.csv`: one row per gamma = 1 sat_count cell of E9, E13 and E13b: `obs_bias` (signed Oracle bias, `obs_se` its SE), `pred_bias` (plug-in population least-squares bias from the realised graph and unit baselines a_i: mean_i tanh(d_i/c) Cov(g,a)/Var(g), g = tanh(s/c)), `c0` (SD of sqrt(n) * bias over graph draws, from the degree distribution), `obs_sqrt_n`, `pred_sqrt_n`, `z_obs_minus_pred`; `e13_oracle_bias_theory.json`: agreement summary over n >= 2000 and the E13b spread. `summary/e13_floor_comparisons.csv`: for each floor variant of `e13_floor_from_bias.csv`, rows agreeing of 24 and comparisons (graph x n x estimator) in which both, one or neither of the two gamma rows agree (of 12).

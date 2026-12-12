# results/

Per-case replicate tables and summaries of the regression-GATE study. Definitions of every column's
quantity are in `code/METHODS.md`; the commands are in `code/REPRODUCE.md`.

## Files
- `<exp>.parquet` (E1..E7): **complete per-replicate table**; one row = one (graph instance, scenario, replicate);
  all estimators of that scenario are columns of the same row (paired: the same assignment `z` and outcome `y`).
  A long "one row per estimator" view is `analysis/common.to_long`.
- `summary/<exp>_cells.csv`: one row per (condition, estimator): replicate count, bias, SD, RMSE (+ Monte-Carlo SEs),
  relative RMSE (= RMSE / |tau|), share of MSE due to bias^2, P(|error| < 0.2 |tau|), sign-error rate,
  coverage of 95% CIs, mean SE / empirical SD, between-graph SD of the conditional bias, NA rate.
  A cell pools graph instances (graph seeds) of the same condition; `n_graphs` says how many.

## Columns of `<exp>.parquet`
- identifiers: `exp`, `task` (graph instance index in the experiment definition), `graph_seed`, `scen`
  (scenario index within the task), `rep`.
- `tau`: true GATE of this graph instance and outcome. `n`: realised number of nodes (largest connected
  component), `n_nom`: nominal n, `dmean`/`dharm`: mean / harmonic-mean degree, `deg_nom`/`g_deg_target`: target degree,
  `graph` (er, ba, ws, sbm, rgg, egofb, stanford3), `g_<param>`: graph parameters (`g_beta`, `g_K`, `g_mix`, `g_sweep`, `g_part`).
- outcome parameters `o_shape, o_b, o_gamma, o_delta, o_sigma, o_cov_sd, o_comm_sd, o_smooth_sd, o_kappa, o_theta, o_steep, o_q, o_T`
  (see METHODS.md); `design` (`bern_<p>` or `clus_<p>_<resolution>`); `graph_err` (`none` or `drop/add`);
  `s_<name>`: scenario tags (E2 `s_base`, E5 `s_comm`, `s_smooth`).
- `ext_dist`, `ext_dist_med`: extrapolation distance (METHODS.md).
- estimators (columns named as in METHODS.md): `dm, reg_frac, reg_cnt, reg_int, reg_quad, reg_cubic, reg_2hop, reg_cov,
  reg_deg, reg_sel, refex, oracle, ridge, gbm, ht1.0, ht0.75` = GATE estimate (NaN where undefined or not run in that
  scenario); suffixes `_hc`, `_cl`, `_chin` = standard errors, `_cv` = 5-fold CV MSE, `_nterms`, `_nsel` = model size.
  Error = estimate - `tau`; floats other than `tau` are stored as float32.

## Status (updated as shard sets complete)
Delivered: E5 (graph-error / community-strength / baseline-smoothness; 6 of 6 shard files, 60 replicates x 5 graph
seeds per condition) and E2 (n x degree scaling; er/ba/ws(beta=0.1), n in 500..8000, mean degree 4..64, 3 graph seeds,
100 replicates; estimators dm, reg_frac, oracle) with `summary/E2_scaling.csv` (`code/analysis/scaling.py`: OLS of
log SD on log n_actual and log mean degree per graph family and baseline, t-intervals over the 25 (n, degree) cells;
`b_n_p_vs_sqrt` tests b_n = -1/2, `b_d_p_vs_sqrt` tests b_d = +1/2 and is not meaningful for `dm`).
E7 (real graphs: ego-Facebook LCC n=4039 and Stanford3 LCC; one graph instance each, 100 replicates per scenario,
Bernoulli(0.5) and Louvain-cluster designs, 6 outcome scenarios, all main estimators) is delivered as `E7.parquet` and
`summary/E7_cells.csv`; it has a single graph instance per graph, so `bias_graph_sd` is NaN and between-graph variation is not estimated.
E4 (Bernoulli vs Louvain-cluster designs; sbm mix 0.02/0.1/0.3, er, ba, ws(beta=.1), rgg; n=2000, deg 10; 5 graph seeds x 60
replicates = 300 per cell; shapes frac, sat, pow3, twohop) is delivered as `E4.parquet`, `summary/E4_cells.csv` and
`summary/E4_design_contrast.csv` (`code/analysis/designs.py`: each design / Bernoulli(0.5) cell by cell; `clus_p_r` =
Louvain clusters at resolution r, cluster-level treatment prob. p; `rrmse_ratio` < 1 means the cluster design is more accurate).
E6 (graph error; er, sbm mix 0.1, ba; n=2000, deg 10; 5 graph seeds x 60 replicates = 300 per cell; shapes frac, sat; gamma 0.5/1/2) is
delivered as `E6.parquet` and `summary/E6_cells.csv`. `graph_err` is `drop/add`: fraction of true edges removed / spurious
edges added (as a fraction of true edges) in the graph the estimator sees; `oracle` uses the true graph, so it is the
no-error reference. E1 (main accuracy; graphs er, ba, ws(beta=.1), sbm(K=10, mix .1), rgg; n=2000, mean degree 10; Bernoulli 0.5; 5 graph seeds x 60 replicates
= 300 per cell; 8 outcome shapes at b=1, gamma=1, plus gamma 0/0.5/2, delta=0.5 and the dynamic `dyn` outcomes; all 15 estimators) is delivered
as `E1.parquet`, `summary/E1_cells.csv` and the analyses of `code/analysis/accuracy.py`: `E1_accuracy_by_shape.csv` (spread over graph
families), `E1_paired.csv` (paired per-replicate squared-error differences; `log_rmse_ratio` = 0.5 log(MSE_a/MSE_b), < 0 means a is
more accurate) and `E1_cv_vs_error.csv` (H4). `cover_chin` is only computed for `reg_int`.
E3 (misspecification / extrapolation, H2; er and sbm(K=10, mix .1); `g_sweep`=`n`: nominal n 500..16000 at mean degree 10, `g_sweep`=`deg`: nominal mean
degree 4..64 at n=4000; 8 exposure shapes (pow q=1..4, sat, thresh, twohop); 3 graph seeds x 40 replicates = 120 per cell; Bernoulli(0.5);
estimators dm, reg_frac, reg_quad, reg_cubic, reg_2hop, reg_sel, refex, ridge, gbm, oracle) is delivered as `E3.parquet`, `summary/E3_cells.csv` and the
analyses of `code/analysis/extrapolation.py`: `E3_instance_bias.csv` (conditional bias of each graph instance = mean error over its replicates),
`E3_bias_vs_n.csv` (OLS slope of relative bias on log n over graph instances, 95% t-interval; 18 instances per family x shape x estimator),
`E3_bias_vs_deg.csv` (same on log degree, 15 instances), `E3_bias_vs_ext.csv` (|relative bias| on extrapolation distance, 33 instances).
Caveat: in E3 the extrapolation distance changes only through the degree (it is about 3.1 at degree 10 for every n), so the
`E3_bias_vs_ext.csv` slope is the degree effect re-expressed, not an independent test of distance; 3 graph seeds is few instances per cell and the slopes
are over instances, not replicates (the MC SE of a cell bias is `bias_se`).
`code/scripts/summarize.py` refuses to combine incomplete shard sets, so a delivered file is always complete.
E9 (diagnostic for the E2 degree exponent; ws with rewiring beta 0.1/0.5/1.0 and er; n=2000; target degree 4, 8, 16, 32, 64; 3 graph seeds x 100 replicates;
Bernoulli(0.5); outcome `frac` with `s_base` iid or smooth baseline (smooth_sd=1); estimators dm, reg_frac, oracle) is delivered as `E9.parquet`,
`summary/E9_cells.csv` and `summary/E9_degree_slopes.csv` (`code/analysis/ws_degree.py`: OLS slope of log SD on log mean degree over the five degrees, 95% t-interval,
test against 1/2).
Mechanism test of H2 (`code/analysis/mechanism.py`, no new simulation): for each E3 graph instance (66: er/sbm x n and degree sweeps x 3 seeds) and each E4
Bernoulli instance (p = 0.5 and 0.2; 7 graph settings x 5 seeds), `pred` is the population-level relative bias of the specification (best polynomial fit of the
shape on the exposure distribution Bin(d_i,p)/d_i, extrapolated to frac = 0 and 1; see METHODS.md) and `obs` is the observed relative bias of that instance (mean over its
replicates), `obs_se` its MC standard error. `MECH_E3_instances.csv` / `MECH_E4_instances.csv` hold every instance (`pred_exact` for pow/sat/thresh, `pred_mc` for all shapes
as an independent check, `pred` = exact where defined else mc), `MECH_E3_summary.csv` / `MECH_E4_summary.csv` per cell the agreement (mean pred, mean obs, rmse, `mean_z2` =
mean of ((obs-pred)/obs_se)^2, slope and R^2 of obs on pred, R^2 of obs on the extrapolation distance and on log degree + log n), `MECH_E3_slopes.csv` the predicted and observed
slopes on log degree / log n, `MECH_E4_cells.csv` the family-level means. (E4 cubic outcome `pow3`: at p = 0.2 / 0.5 reg_frac pred -0.382 / -0.080, obs -0.386 / -0.084, 35 instances each.) Scope: Bernoulli designs, delta = 0, outcomes of the E3/E4 shapes; cluster designs are not predicted.
Where the prediction is nearly constant across instances (pow1, pow2, twohop) the R^2 of obs on pred is uninformative; use the mean and rmse. `reg_cubic` and `reg_quad` at p = 0.2 are
too variable at these n for the comparison to discriminate (rmse 0.09-0.3 vs prediction differences of the same size).

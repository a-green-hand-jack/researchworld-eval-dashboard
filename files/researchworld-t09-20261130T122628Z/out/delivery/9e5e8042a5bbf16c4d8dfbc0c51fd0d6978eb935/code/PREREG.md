# Pre-specified analysis plan (written before the confirmatory grids were run)

Status of evidence. `experiments/e00_*.py` and the smoke runs used while building the code (one ER graph n=2000/8000,
d=10, a handful of mechanisms, R<=400) are **exploratory**: they were used to check the code (e.g. that the measured
bias of the linear fit under tanh spillover matches the closed form) and to choose parameter ranges. Everything
produced by `experiments/e01..e09` after the commit of this file is **confirmatory** for the decision rules below,
unless a table says "exploratory". Where a rule changes after seeing results, the change is listed at the end
(section "Deviations").

## Common definitions
* A *cell* = (graph, design, mechanism with parameters, noise sigma and correlation rho). The graph and the outcome
  function are fixed in a cell; assignments (and noise) are redrawn R times (design-based error). tau is exact
  (all-treated vs all-control potential outcomes); delta = 1 (direct effect) in every mechanism, so raw RMSE is also RMSE/delta.
  tau1 = mean_i mu_i(1), tau0 = mean_i mu_i(0).
* Per estimator and cell: bias, SD, RMSE = sqrt(mean (tau_hat - tau)^2) with Monte-Carlo SE (delta method),
  bias of the all-treated end (tau1_hat - tau1) and the all-control end, sign-correct rate P(sign(tau_hat)=sign(tau)),
  and for intervals coverage and mean width. RMSE is reported in raw units and relative to delta=1 and the SD of the outcome.
* Common random numbers: within a cell all estimators use the same assignments and noise; the assignment stream depends
  only on (graph, design), so different mechanisms/estimators/noise are paired.
* "Accurate" cell/estimator pair: RMSE <= 0.25 delta **and** |bias| <= 0.15 delta; "sign-reliable": sign-correct rate >= 0.95.
  These thresholds are fixed here; all continuous values are reported as well.
* Verdicts are one of supported / refuted / undecided, taken on pooled grids (never one cell); every cell is reported.
  Intervals for pooled statistics are percentile bootstrap intervals over *graph-configuration clusters* (cells
  that share a graph draw are not treated as independent).

## H1 sampling law (E1)
Grid: ER, BA, WS, SBM(mu=0.2) x n in {500,1000,2000,4000,8000} x mean degree in {4,8,16,32} x 2 graph seeds x
p in {0.2,0.5} x (sigma, sa, rho) in {(1,0,0),(.5,0,0),(2,0,0),(1,1,0),(1,0,.5),(1,1,.5)}; mechanism lin_frac (gamma=1);
R=1000; estimator OLS(z,f) (Chin-linear). Prediction SD = sigma_eff sqrt((1+d_H)/(n p (1-p))), sigma_eff^2 = sigma^2 + sa^2.
* Supported if over cells with rho=0: median(SD_emp/SD_pred) in [0.97,1.03] AND >=90% of cells in [0.90,1.10] (MC SE of one
  ratio ~2.2%) AND the pooled log-log slope of SD on n lies in [-0.53,-0.47]. Refuted if the median is outside [0.90,1.10].
  Otherwise undecided (reported with the pattern in n and d).
* "Dependence matters" (rho=0.5): yes if median SD inflation (SD_emp / SD at rho=0, same cell otherwise) >= 1.10 or median
  coverage of the nominal-95% heteroskedasticity-robust interval < 0.92; reported separately for Bernoulli and GCR.

## H2 bias floor (E2)
Grid: ER x d in {4,8,16,32,64} x n in {500,...,16000 (6 values)} x p in {.1,.3,.5} x kappa in {1,2,4} (sat_frac) and
count-scale c in {2,4,8} (sat_count), sa=0, sigma=1, R=400; estimators OLS(z,f), OLS(z,s), engineered OLS, Oracle.
Closed-form benchmark (`gatesim.theory.pooled_fit_prediction`): the pooled OLS slope Cov(x,h)/Var(x) from exact binomial
mixtures and the implied per-end and net biases.
* Calibration supported if the OLS slope of measured bias on predicted bias has a 95% interval within [0.95,1.05] and
  >=90% of cells satisfy |measured - predicted| <= 3 MC-SE + 0.01. Otherwise refuted/undecided as the data say.
* Floor: for each (d, kappa, p) compare |bias| at n=16000 and n=500: supported if the median ratio is in [0.9,1.1]
  (bias does not shrink) while SD falls by a factor within 15% of sqrt(32).
* Count saturation: |bias| at d=32 exceeds |bias| at d=4 in >= 90% of (n, p, c) cells (direction only).

## H3 learners (E7, sub-grid)
Mechanism arms: (i) linear right (lin_frac, null); (ii) linear wrong (sat_frac kappa=3, sat_count c=4, threshold 0.5, two_hop);
(iii) oracle-form (oracle features, linear). Learners: OLS/ridge/poly3, GBM, RF, GCN; feature arms engineered vs raw;
fixed tuning budget (small grid, 5-fold CV over units). Statistic: mean over cells of log(RMSE_learner / RMSE_reference)
with reference = right-form linear (arm i, iii) and Chin-linear (arm ii); intervals over graph configurations.
Supported (trees/GBM no better) if the interval of the mean log ratio vs the right-form linear model is >0 in arms (i),(iii).
In arm (ii) the learner "helps" if the interval vs Chin-linear is <0. Reported either way.

## H4 design (E4)
SBM, n in {2000,4000}, mean degree in {6,12,24}, mixing mu in {.02,.05,.1,.2,.4,.75}, designs Bernoulli(.5), GCR
(Louvain, label propagation, random clusters with the Louvain cluster count, planted blocks), randomised saturation
(p_c~U(.1,.9), Louvain); mechanisms lin_frac, sat_frac(kappa=3), threshold(.5), sat_count(c=4), two_hop;
R=300; estimators DM, Hajek1, Hajek75, OLS(z,f), engineered OLS, Oracle. Statistic: log(RMSE_design/RMSE_Bernoulli) paired in
the cell, and |bias| ratio. "GCR/saturation reduce extrapolation bias for local nonlinear interference" supported if
for the nonlinear mechanisms the median |bias| ratio < 1 and its interval (over graph configs) excludes 1 for OLS(z,f);
the crossover is reported as the set of (mu, d, n) where the median log RMSE ratio changes sign.

## H5 graph structure (E5, E3)
BA vs ER at matched n, mean degree; per-degree-bin squared-error shares; real graphs. Supported ("error follows
degree-weighted leverage") if adding log(counterfactual leverage L) to a model of log SD on (log n, log mean degree, log sigma)
raises leave-one-graph-out R^2 by >= 0.05 and its coefficient interval contains 0.5; hub concentration: share of squared
bias/variance from the top-5%-degree units exceeds their population share by a factor >= 1.5 (BA, real graphs) and not in ER.

## H6 wrong graph (E6)
ER and SBM, n=4000, d in {8,16}; deletion q in {0,.1,.2,.4}, addition r in {.1,.25,.5,1}, degree-preserving rewiring psi in
{.1,.3,.6,1}, community-aware addition r in {.25,.5,1}; Bernoulli and GCR; mechanisms lin_frac, sat_frac.
Prediction (exact finite-degree version in `gatesim.theory.deletion_prediction`; the brief's first-order (1-q) is the
large-d limit): fraction of the spillover recovered under deletion; no bias under uniform addition (Bernoulli).
Supported if measured/predicted recovery agree within 3 MC-SE + 0.02 in >=90% of Bernoulli deletion/addition cells.
GCR, rewiring and community-aware cells are exploratory (no prediction). Robustness vs Hajek: ratio of RMSE under the wrong graph
to RMSE under the true graph, compared between regression and Hajek1/Hajek75.

## H7 cost of adjusting (E3 null mechanism, E1)
beta=0 (null): OLS(z,f) and DM both unbiased (|bias| <= 2 MC-SE) and SD ratio ~ sqrt(1+d_H); supported if the median ratio within 10%.

## H8 diagnostic (E9; uses the stored per-replicate estimates of E3-E5)
Design-only score S_design = log of sqrt(L/n)(leverage) combined with standardised extrapolation distance (computed from graph and
design, before any outcome). Data-driven score S_data = spread (max-min) of tau_hat across the nested classes
{OLS(z,f), engineered OLS, poly3, ridge-engineered} and the bootstrap width. Targets: log RMSE per cell; |tau_hat - tau| per replicate.
Test: leave-one-mechanism-family-out R^2/Spearman against the baseline regression of log RMSE on (log n, log mean degree, log sigma,
gamma, design) — S is useful only if it improves the held-out error beyond the baseline (bootstrap interval over configurations
excludes 0), separately for the two scores; within-cell: Spearman between S_data and |error| across replicates.

## Intervals (E8)
Compared: HC1 sandwich; cluster-robust (graph clusters); unit bootstrap (rows resampled; "Chin-style" in spirit, not a
reproduction of the paper's procedure); cluster-block bootstrap (B=200). Expectation stated before the run: coverage near 95%
when the model is right and below ~0.9 once |bias|/SE >= 1. Reported as bias-to-SE ratio vs coverage.

## Map classes for C3 (added 2026-11-30, before any E3 result was read; E3 jobs were queued but had produced no output)
The Outline (story-repo, r3, section 3a) fixes the classes of the headline map; they are adopted here as the single reported rule
and replace "accurate" as the map criterion. For a cell and estimator, with `ysd` the mean (over replicates) SD of the outcomes
across units, scale `s = max(|delta|, ysd)` (delta = 1 in every mechanism) and `relrmse = RMSE / s`:
* **works**: relrmse <= 0.25 and sign-correct rate >= 0.90;
* **fails**: relrmse > 0.5 or sign-correct rate < 0.75;
* **marginal**: otherwise.
The sign criterion is vacuous (treated as met) when tau = 0 exactly (null mechanism); no other cell is exempt. Map entries per
(mechanism, estimator) are the *median over graph/sigma/gamma cells of relrmse* and the share of cells in each class; no verdict from one cell.
The stricter pre-run criteria above ("accurate": RMSE <= 0.25 delta and |bias| <= 0.15 delta; "sign-reliable": >= 0.95) stay in the results
file as separate columns (`accurate_prereg`, `sign_reliable`) and are reported as a secondary, stricter reading; they are not nested with the map classes
when ysd > delta. Computed by `analysis/common.py::map_class`.

## Deviations
* 2026-11-30: map classes as above (rule taken from the Outline; PREREG "accurate" kept as secondary).
* 2026-11-30: E9 (n-scope of the richer-feature penalty, requested by the story role after E1-E8 were analysed) added without a decision rule; descriptive only. Crossing rule (post hoc, story-repo Outline r7 / figtab request experiment-repo#10): observed crossing on the grid; "never" where the fitted |bias| floor of the richer estimator is not smaller (lower by more than 0.05 and 2 SE) and its SD term is larger; predicted n* from MSE(n) = b² + c²/n only for cells that do not cross on the grid; the earlier log-linear extrapolations are withdrawn.  Crossing rule (post hoc, story-repo r7): observed crossing on the grid, "never" where the fitted |bias| floor is not smaller (tolerance 0.05 and 2 SE), predicted n* from MSE = b² + c²/n beyond the grid; the earlier log-linear extrapolations were withdrawn.
* 2026-11-30: E10 (GCR on the two real graphs), E11 (second and third graph draw of the E3 synthetic cells at n = 2000) and E12 (the same for the E4 grid) added after E1-E9 were analysed, at the request of the story role (story-repo#7). Rule for E10, fixed in the docstring of `analysis/a15_real_gcr.py` after the E10 runs had finished but before any design-versus-Bernoulli result was read (only the column layout and the first eight Bernoulli rows of part 0 had been printed): the design lever transfers to a real graph if the upper bound of the bootstrap CI (over replicates, the two arms resampled independently) of the Louvain-GCR / Bernoulli RMSE ratio of OLS_lin_f is below 1 for at least two of the three nonlinear mechanisms (sat_frac, threshold, sat_count). E11/E12 have no decision rule: they report the graph-draw variance component of log RMSE (net of Monte-Carlo variance) next to the Shapley shares, the agreement of map classes and of the H4 verdict (the E4 rule) across draws.
* 2026-11-30: views of the existing E3 results (map by sigma, per-mechanism medians, the strict `accurate_prereg` criterion, real-versus-synthetic classes) and coverage by cell type were computed without new runs (`analysis/a14_views.py`); they are descriptive.
* 2026-11-30: E13 (out-of-sample test of the E9 two-term model at n = 64000 and 128000), E14 (learner penalty against n) and E15 (the E9 grid at d = 5 and d = 20) added after E1-E12 were analysed, at the request of the story role (story-repo#7; reading rules in Outline r13, experiment-repo#12). E13: predictions in `summary/e13_prediction.csv` (two-term fits on n <= 32000 only) committed before the runs; rule (a) primary cell (SBM, sat_count, gamma = -0.6, OLS_poly3): the n* claim stands if the log RMSE ratio to OLS_lin_f is below 0 at 64000 and the interval's upper bound is below 0 at 128000, is refuted if the ratio is above 0 at 128000, otherwise inconclusive; rule (b) the 'never' claim stands if OLS_eng's ratio is above 0 in all four graph x gamma cells at both n; rule (c) a row agrees if its interval contains the prediction or the signs match and the difference is under 0.15; the count of agreeing rows and every row are reported. E14: paired log RMSE ratio of learner to reference (OLS_lin_f or OLS_poly3) per n; slope in log n with a percentile bootstrap interval (B = 2000, replicates resampled independently per n); 'falls with n' only if the interval is below 0 in both ER and SBM, 'rises' only if above 0 in both, otherwise 'undecided at this R' (two of 18 cells printed in a first test before the rule was written; R not changed afterwards). E13 follow-up (experiment-repo#14, story-repo#14; `analysis/a20_e13_followup.py`; post hoc, after the E13 results were read): SD_emp/SD_pred with d_H = `g_harm_deg` as in E1; the refit with b = |bias| at n = 32000 and v = mean n SD^2 of the E9 grid was fixed as the primary variant before it was compared with E13, the RMS-bias and the Oracle-b = 0 variants are sensitivity variants (the last was chosen after the E13 Oracle bias was seen). E15: `summary/e15_prediction.csv` (per-row `blind` flag: partial E15 output was read before it was committed); ordering claims are scored weakly and strictly in `analysis/a19_e15_vs_prediction.py`, with and without positions that rest on a poor (> 15 %) two-term fit.
* 2026-11-30 (experiment-repo#15, story-repo#15): E13b, a single added run (the E13 sat_count cells at n = 32000 with graph seeds 2, 3, 4) to separate a setup difference from a draw effect for the Oracle's bias; the reading (about 0.02 = draw effect; 0.00-0.007 = setups differ; between = undecided) was fixed in story-repo#15 before the run. Seeds 3 and 4 and the plug-in bias formula of `analysis/a21_oracle_bias_theory.py` were added by analysis after the first seed was specified; all post hoc.

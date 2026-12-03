# Analysis plan (written before the main sweeps; deviations are logged at the bottom)

Estimand, replication, estimators and hypotheses H1-H10 are the Brief's (`idea-repo` wiki, rev. 4). This file fixes the
operational choices that the Brief leaves to the experiments, **before** the sweeps that evaluate them run.

## Common conventions
* tau = mean_i[y_i(1)-y_i(0)] exactly (eps frozen). One replicate = one assignment draw; all estimators share (z,y).
* Noise scale s: sigma_e = sigma_a = s (baseline alpha_i has a community-shared half). "sigma = 0" slices set both to 0,
  so that every deviation from the model is design-induced.
* Direct effect beta = 1, corner spillover gamma = 1 (so |direct|+|indirect| = 2 = the error scale `S`) unless a cell says
  otherwise; h is normalised so h(1)-h(0) = 1.
* Cell metrics (computed over assignment replicates, within a graph draw, then averaged over graph draws; across-graph SD
  reported separately): bias, SD, RMSE = sqrt(bias^2 + var); normalised RMSE = RMSE/S and RMSE relative to DM; sign-error rate
  (sign(tau_hat) != sign(tau)); undefined rate. Monte Carlo SEs: bias SE = SD/sqrt(R); RMSE SE by bootstrap over replicates.
  Paired differences between estimators use the same draws, CI by bootstrap over replicates.
* R = 300 assignment replicates per graph draw; synthetic graphs: 3 graph draws (outer loop; redraws graph, community
  effects, frozen noise); Stanford3 / ego-Facebook: assignment only (BFS subsamples redraw the seed node when n < full).

## Predictors evaluated out of sample (H1, H2, H1')
* Bias floor (H2): `exact_bernoulli` (degree-distribution Binomial projection; nothing fitted, no Monte Carlo) for
  homogeneous responses under Bernoulli designs; `mc_projection` (R_pop=400 design draws, noise included, nothing fitted to
  the experiment) for heterogeneous responses / GCR. Compared with measured bias (identity line, MC CI).
* Variance (H1): V_iid = mean(e^2) L / n (textbook) vs V_sand = Dphi' Q^-1 Omega Q^-1 Dphi / n (Omega: covariance over the design
  of the score), vs measured Var over replicates; ratios and R^2 on log scale, reported on the sigma=0 and sigma>0 slices.
  Refutation rule of the Brief: ratio outside [0.7, 1.4] on a regime the model claims to cover.
* Corner distance Z (H1'): Z_1, Z_0 from the Binomial-exact feature covariance (degree distribution) and, as alternatives,
  the closed forms with mean degree and with harmonic-mean degree. Collapse is judged by R^2 / rank agreement of
  log(variance) and |bias| on Z across graph families, with Stanford3 and ego-Facebook as held-out graphs.

## Diagnostic (H6) -- definitions fixed here
Data-only scores per experiment (no access to the truth), for the fixed REG-L feature set (1, z, g):
* EV (primary, extrapolation validation): split units by exposure g into a training part (g below the q-th quantile, q = 0.7
  for the treated corner using z=1 units; mirrored, g above the (1-q)-th quantile, for the control corner using z=0 units),
  fit REG-L on all units of the training part, predict the held-out tail units, e_c = mean(y - yhat) over the held-out
  units of that corner. Scale to the corner distance with the quadratic rule (error of a locally-linear fit of a smooth h
  grows like the squared distance): EV_c = |e_c| (D_c / D_h)^2 where D_h = mean exposure gap of held-out units from the
  training centroid and D_c = gap of the corner (1 or 0) from the same centroid; EV = |EV_1 - EV_0| signed combination is
  not used: EV = EV_1 + EV_0 (a conservative sum). The linear-scaling variant (exponent 1) is reported as a secondary.
* Spread (competitor ii): max - min of tau_hat over {L, Q, C3, GBM}.
* Curvature bound (competitor iii): Mhat = 2|c2| from the REG-Q fit; |bias| <= Mhat * max(gbar, 1-gbar).
* Baseline: leverage-only score sqrt(L) (predicts variance only), and sd(y)-scaled versions.
* Evaluation: Spearman correlation (per experiment, pooled over the grid and, separately, between cells using the
  cell-mean score) with the true |bias| (exact/MC projection) and with the realised |error|; flag = score > 0.1 SD(y); the
  event is true |bias| > 0.1 SD(y) (stated threshold; sensitivity to 0.05 and 0.2 reported), precision/recall and AUC.
  Failure cases (omitted 2-hop, threshold, peer equilibrium) are reported separately and not pooled into the headline number.

## Inference (H7)
Intervals for REG-L, REG-Q, REG-O: iid OLS, HC0 sandwich, block bootstrap (Louvain blocks, B = 100, percentile), each as
tau_hat +/- 1.96 se (percentile for the bootstrap). Bias-aware interval: tau_hat +/- (1.96 se_boot + b) with b = the
curvature bound of competitor (iii) using (a) the *declared* bound M (oracle value of sup|h''| of the cell's h, reported as
such) and (b) the estimated Mhat. Coverage over assignment replicates with MC SE (binomial); width reported.

## Deviations log
(dated; every entry says what was changed relative to the text above or the Brief, and why)
1. 2026-11-28, before any main sweep: REG-G first had a count feature collinear with the fraction feature (SD 1.34 vs 0.27
   for REG-L). Redefined as G = [z, frac1, frac2, log degree, z*frac1, frac1*log degree] (no count). Main sweeps use the
   redefined set only.
2. 2026-11-28: the diagnostic `bound_c` (curvature bound) is computed as Mhat*(gbar^2+(1-gbar)^2)/2, which is the exact
   bound of the quadratic fit's error at the corners for a Binomial exposure centred at gbar; the text above in the
   diagnostics paragraph (`max(gbar,1-gbar)`) is superseded. The bias-aware interval uses the same expression.
3. 2026-11-28: the `spread` score (competitor ii) is computed over {L, Q, C3} in the main grid (cheap, every replicate);
   the variant adding GBM (`spread_ml`) is computed only in the learners suite, because boosting at every replicate of
   the 288-cell diag grid does not fit the budget.
4. 2026-11-28: H9 pooled regressions use no period fixed effects (potential outcomes have no time trend, there is no
   carry-over by construction); the staggered design is therefore labelled a design with extra measurements and a
   no-carry-over assumption, as the Brief requires.
5. 2026-11-28: no baseline has needed to be run other than as published so far. HT/Hajek: exact probabilities for the strict
   all-neighbours-same-arm exposure; the relaxed (>= 1-kappa') exposure uses Monte Carlo probabilities (R = 2000).
6. 2026-11-28, after seeing the first diag results (before any decision on the diagnostic was taken): the first run of the `diag` suite
   gave an EV score dominated by noise (the quadratic distance scaling (D_c/D_h)^2 multiplies the held-out mean error by 15-60), so
   the primary EV at the stated threshold 0.1 SD(y) flags every experiment, including the exactly linear response. That run is kept
   out of the delivery (`results/_old/diag_v1`, not used in any table); the suite was re-run (same seeds, so identical EV values) with
   the raw pieces of EV stored (signed corner errors e1, e0, scale factors s1, s0 and a naive standard error of each corner error),
   so that signed-combination and noise-floor variants of EV can be reported *alongside* the pre-declared primary, which stays the
   headline. Variants are labelled post hoc in every table.
7. 2026-11-28: `theory.exact_bernoulli` is the exact projection only for 1-hop responses (h of the neighbour *fraction*) with
   homogeneous effects; it raised an error for the count response (36 diag cells failed and were re-run) and would silently have
   given a wrong "exact" value for responses with 2-hop spillover (w2 > 0). It is now only called when the response is 1-hop
   (kind exp / pow / thresh, w2 = 0, no heterogeneity); other cells use the Monte Carlo projection (`mc:`). Tables never use the
   exact value for w2 > 0 cells. (Spine suites are unaffected: all their responses are 1-hop.)
8. 2026-11-28: suite `cross` added (crossover map vs design-based baselines) after the spineD results showed that the baselines
   win only where the noise or the leverage is outside the spine grid (Hajek at sigma <= 0.2 and d <= 12; difference in means on
   dense small graphs).
9. 2026-11-28, after the diag suite finished (288 cells): the pre-declared primary EV does not discriminate (in-model cell-level Spearman
   with |bias| 0.11, AUC 0.59 at t = 0.1; flag rate 100%, including the exactly linear response). To say *why*, the table
   `diag_posthoc` (post hoc, not a replacement of the primary) uses the stored pieces as a signed bias estimate
   b = -e1*s1 + e0*s0 with noise se_b, and compares se_b with the sampling SD of REG-L itself. The headline stays the pre-declared EV;
   the variants and `diag_posthoc` are labelled post hoc wherever they appear.
10. 2026-11-28, after the tangent suite finished (64 cells): the pre-declared H9 estimator (pooled REG-L over the panel's periods, deviation 4)
   removes only 17-50% of the bias floor (e.g. d = 8, concave: -0.198 under repeated p = .5, -0.125 under the staggered rollout with T = 11),
   because a *pooled* linear fit is still a linear fit. The Brief's statement of H9 is about averaging the *local* regression over p, which is
   a different estimator, so the suite `tangent2` (post hoc; same cell ids, hence the same assignment draws, so its pooled L column reproduces
   `tangent` exactly) adds TAN = mean over periods of the per-period REG-L estimate and TANs = (sum over periods)/T (trapezoid weights on the p
   grid t/T, which leaves out the two end intervals). Both are labelled post hoc wherever reported; the pooled estimator stays the declared one.
   Table `tangent_summary`. The estimator TANs, which has a built-in -(1/T)*(local slope) end-interval bias, is reported as a negative result.
11. 2026-11-28, after the gcr suite finished (210 cells): the planted SBM of the declared grid (k = 40 blocks, n = 4000, d = 16, p_in/p_out = 1..30)
   is only weakly clusterable: the share of edges inside blocks is 99r/(99r + 3900) = 2.5%, 7%, 20%, 43% for r = 1, 3, 10, 30, so no cluster design can
   have a small cut there (measured cut 0.56..0.93) and H5's "benefit on SBM" was tested only where the structure is weak. The suite `gcr2`
   (post hoc; same estimators and design grid, r = 100, 300, 1000, i.e. in-share 71%, 88%, 96%) adds the strongly clusterable end; the table
   `gcr_summary` joins `gcr` and `gcr2`. The declared grid is kept as the primary result and `gcr2` is labelled post hoc wherever reported.
12. 2026-11-28, after the learners suite finished: the suite was planned with R = 50 x 2 graph draws = 100 replicates per cell (boosting, forests
   and GCN refits at every replicate cost 3003 s for 30 cells), below the 200 the plan requires. The paired RMSE-ratio intervals were already
   narrow (median upper/lower ratio 1.03-1.47), but the commitment is 200, so `learners2` (same 30 cells, graph seed 1, i.e. two fresh graph draws,
   R = 50 each) was run and the H10 tables pool both suites (`analysis.load("learners+learners2")`: 4 graph draws x 50 = 200 replicates per cell).
   The learners suite has no exact projection (theory `mc:L` only), so `bias_pred` there is the Monte Carlo projection.
13. 2026-11-29, corner-mass tables (H9'', `python -m netgate.corner SUITE ...`): the first two submissions of the corner-mass job (h9; h9y, gcr, gcr2) failed at start
   (`No module named 'netgate'`: the job was started without `PYTHONPATH=src`); no replicate or table was produced by them.  They were resubmitted unchanged with
   `PYTHONPATH=src` and finished (h9 228 cells, h9y 64, gcr 210, gcr2 63).  The held-out suite `h9z` ran as two shards of 72 cells (`--shard 0/2`, `1/2`), all 144 cells ok.
   `corner_mass_<suite>` are written by `netgate.corner`, not by `netgate.tables all`.  After the H9 code additions the generic `cells_<suite>` tables carry three more
   columns (`des_a`, `des_b`, `tier`, empty for these suites); every earlier column is value-identical to the previously committed table.

## Brief rev. 5 protocols (H3' held-out test, H9' cluster-level p design) -- declared 2026-11-29, before the suites `h3ho`, `h9`, `h9x` were run
(Request: experiment-repo#4 from idea-repo; the predictions are those of Brief rev. 5. Everything below was fixed before any replicate of these
suites existed; the suites' code and grids are in `suites.py` at the commit that carries this section. Deviations after this point go to the log above.)

### H3' -- strict / relaxed Hajek vs REG-L on held-out cells (suite `h3ho`, 332 cells, 3 graph draws x 300 assignments, graph/response seed 2)
* Held-out grid (none of these (family, n, degree, p, noise) combinations was run before; the earlier HT/Hajek cells are ER n = 4000, p = .5 or
  n = 4000, p in .1..9 with sigma = 1; the statement of H3' came from them): p in {.35, .65}; noise sigma (= sigma_a = sigma_e) in {.15, .5, 1.5};
  responses {lin, conc (q = .5), conv (kappa = 3)}; ER n in {1500, 6000} x mean degree {3, 5, 8, 12, 18} (all three responses); BA m in {2, 3, 5},
  RGG mean degree {5, 9, 14}, SBM (k = 30 blocks, r = 10) degree {5, 9, 14}, WS k in {4, 8, 12} (beta = .1), all n = 3000 (conc, conv); Stanford3
  BFS subsample n = 2000 (conc, conv; sigma in {.5, 1.5}).  Families: ER, BA, RGG, SBM, WS, Stanford3.
* Prediction, from the degree sequence, the potential outcomes and the design alone (stored by the runner before any estimator is run;
  `htpred.py`): N_e^1 = sum_i p^(d_i+1) (treated arm), N_e^0 = sum_i (1-p)^(d_i+1) (control arm), P_def = (1-exp(-N_e^1))(1-exp(-N_e^0)),
  Hajek MSE V_H = s_1^2/N_e^1 + s_0^2/N_e^0 with s_a^2 the variance over units of y_i(a) (frozen noise included), REG-L MSE = B^2 + V_sand with B the
  exact (binomial) projection bias of REG-L and V_sand the Monte Carlo design sandwich (R = 600 draws).  Cell value = mean over the 3 graph draws.
  *Predicted winner = Hajek iff P_def >= .5 and V_H < B^2 + V_sand; otherwise REG-L.*  Secondary (labelled): V_pois (Horvitz-Thompson
  linearisation with the degree-dependent weights, units with pi < 1/900 left out).
* Measured, from the strict Hajek HJ0 and REG-L on the *same* assignments: the share of replicates in which HJ0 is defined (both arms non-empty);
  MSE ratio HJ0/L on the replicates where HJ0 is defined (paired percentile bootstrap, 400 resamples, 95% CI).  *Measured winner = Hajek iff HJ0 is
  defined in >= 50% of the replicates and the CI of the MSE ratio lies below 1; = REG-L iff HJ0 is defined in < 50% or the CI lies above 1;
  otherwise the cell is a tie (CI covers 1) and is left out of the primary accuracy (reported).*
* Criteria (H3' holds as stated only if all three): (a) the predicted winner agrees with the measured winner in >= 80% of the decisive cells
  overall and >= 70% within every family with >= 10 decisive cells; (b) |predicted P_def - measured defined share| <= .15 in >= 80% of cells, and
  the mean number of exposed units per replicate equals N_e within 15% where N_e >= 5; (c) across the cells where Hajek is defined in >= 50%,
  the OLS slope of measured on predicted log(MSE_H/MSE_L) lies in [.7, 1.3] (R^2 reported).  Cells with a predicted MSE ratio within a factor 1.25 are
  reported as borderline and excluded from a second accuracy figure.  If a criterion fails, the paper reports who wins where, from the map below.
* Regime map (table `h3_regime`): per cell N_e,min = min(N_e^1, N_e^0), the noise scale s = sd of y(1) and s/|B|, the predicted and measured winners.
  Cells with B = 0 (lin) sit at s/|B| = infinity and are kept in the table.
* Practical HT: relaxed Hajek HJx{10, 25, 40} with exact binomial exposure probabilities (Bernoulli design).  Declared kappa' rule (data-free):
  the smallest kappa' in {0, .10, .25, .40} with min(N_e^1(kappa'), N_e^0(kappa')) >= 25 (else .40); `oracle-best` = the kappa' of the four with the
  smallest measured RMSE (optimistic, labelled).  Reported against REG-L (paired RMSE ratio with CI) and against strict Hajek.
* Reference group (used to state H3'): ER cells of spineD, cross, spineP with HJ0, same prediction computed on the regenerated graph, labelled
  `in-sample`; the held-out result is the one that counts.

### H9' -- cluster-level treatment probabilities (suites `h9`, `h9x`; graph/response seed 3; 3 graph draws x 300 assignments, whole Stanford3: 1 graph x 900)
* Design `cbern(a, b, res)`: Louvain clusters of the realised graph at resolution `res` (seeded by the graph draw); every replicate draws p_c ~ U[a, b]
  independently for each cluster and treats the units of c independently with probability p_c; the same single outcome measurement per unit as Bernoulli.
  Wide (a, b) = (.05, .95), narrow (.2, .8); Bernoulli(.5) is width 0.  Graphs: strong-community SBM (n = 4000, k = 40 planted blocks, d = 16, p_in/p_out = 300:
  88% of the edges inside blocks), RGG (n = 4000, d = 16), Stanford3 (BFS subsample n = 4000, and the whole graph).  Estimators REG-L, REG-Q, REG-O
  (reference, main grid only).  Responses {lin, conc, conv, thresh}.
* Declared grids: A main (3 graphs + whole Stanford3 x 4 responses x {Bernoulli, narrow, wide, GCR(p = .5, same Louvain clusters)}, sigma = 1, Louvain
  resolution 1); B number of clusters K (SBM planted k in {10, 20, 40, 80, 160}; RGG and Stanford3 at Louvain resolution {.25, .5, 1, 2, 4, 8}; conc and thresh;
  sigma = 1; Bernoulli, narrow, wide, GCR); C regime map (SBM with blocks of 100 units, n in {2000, 4000, 16000}, sigma in {.25, .5, 1, 2}; conc and
  thresh; Bernoulli, narrow, wide); D coverage (3 graphs x {conc, conv, thresh} x {Bernoulli, narrow, wide} x sigma in {.3, 1}, with the H7 intervals);
  comparators: pooled two-period Bernoulli (p1, p2) in {(.2, .8), (.05, .95)} (two measurements per unit: *extra measurement cost*, labelled) and GCR at the same clusters.
  K is the realised number of Louvain clusters (graph table).  Any cell run later and not in these grids is labelled `exploratory` (column `tier`).
* (i) Bias prediction without fitting: the Monte Carlo projection bias of REG-L / REG-Q over *this* design (2000 draws of the design incl. the p_c; a
  second independent 2000-draw run gives the Monte Carlo error of the prediction).  Test: per declared cell, |measured - predicted| against
  sqrt(bias_se^2 + MC error^2); across cells, the OLS slope of measured on predicted bias.  H9'(i) holds if the slope lies in [.9, 1.1] and >= 80% of the declared
  cells have |difference| <= max(3 combined SE, 10% of |predicted|); it is refuted otherwise.
* (ii) Bias reduction: |bias| of REG-L / REG-Q under narrow and wide against Bernoulli(.5) on the same graph and response, by support width and by K; the claim
  needs a reduction that exceeds 3 combined SE and is less than 100%.  SD and RMSE alongside (bias, sd, RMSE vs width and K).
* (iii) Regime map: sign of RMSE(design) - RMSE(Bernoulli) (delta-method SE) over sigma and n (grid C) and graph x response (grid A).
* (iv) Coverage (grid D): iid, HC0, block bootstrap (normal and percentile), bias-aware = boot interval +/- the H7 data-only curvature bound (rule unchanged:
  Mhat = 2|c2| from the REG-Q fit, bound = Mhat (gbar^2 + (1-gbar)^2)/2) and, for conc/conv, with the declared M; binomial MC SE.  Also the exposure
  support (sd and 1%-99% range of g) and the s.e./SD of the quadratic coefficient c2 under each design.
* Reported either way; a null (no reduction beyond MC error, or no coverage gain) is a result.

### Optional (item 3 of the request): sandwich/Lambda vs graph transitivity and neighbourhood overlap
Post hoc, from the existing `collapse` and `spine` tables, with the transitivity and mean edge-wise neighbourhood Jaccard overlap computed on the regenerated graphs;
labelled post hoc; Spearman and log-log R^2 between the sandwich / Lambda ratio and each statistic, by graph family.  Reported either way.

### Follow-up requested in Brief rev. 6 (declared 2026-11-29 before the runs below; everything here is labelled `added after the declaration` / `exploratory`)
* **R' on the in-sample cells** (no runs; `h3_rprime`): R' = {min-arm N_e >= 25 and sigma/B <= 2 => Hajek, else REG-L}, stated from the held-out regime map, scored without
  tuning on the 250 in-sample cells (spineD, cross, spineP); accuracy over decisive cells, false-positive (R' says Hajek, REG-L wins) and false-negative counts, next to
  the H3' declared rule and to the always-REG-L baseline.
* **Data-side variance** (no runs; `variance_se`, `variance_se_summary`, from `cover` and the `h9x.cov` cells): per cell, estimated s.e. against the true sd of the
  estimator over assignments (sd = sqrt of the mean over graph draws of the variance over replicates); ratio of root-mean-square s.e. to sd for iid, HC0, block
  bootstrap (REG-L) and iid, HC0 (REG-O); implied effective number of independent units n_eff = n (se_iid / sd)^2; by response class and n, Bernoulli vs cluster-level p.
  No 2-hop HAC estimator existed in the code; the cluster-robust sandwich (CR1) is added in `h9y` (next item) for the cluster designs.
* **`h9y`** (new suite, strong-community SBM and RGG, n = 4000, sigma = 1, responses lin, conc, conv, thresh, 3 graph draws x 300 assignments, seed 3; plus SBM with planted
  k in {10, 20, 80, 160}, conc and thresh): designs Bernoulli(.5), U[.2,.8], U[.05,.95], and the two-point laws p_c in {.2,.8}, {.05,.95} (prob 1/2 each), same K and same
  measurements; REG-L and REG-Q with MC projection bias (1000 draws).  Reported per cell: (a) corr(z, g), VIF = 1/(1 - rho^2), condition number of the correlation matrix
  of (z, g), sd(g); direct and spillover coefficients (b_z, b_g) with bias against the exact-projection coefficients is *not* computed (only the GATE projection is), so
  b_z, b_g are reported with their MC sd and their HC / cluster-robust s.e.; (c) s.e. of tau-hat from HC0, CR1 (clusters = design clusters, Louvain res. 1 for Bernoulli),
  block bootstrap, each as a ratio to the MC sd over the design; (d) SE of the data-based bias estimate against support width, from the `h9` CURV columns (se of c2 times
  gbar^2 + (1 - gbar)^2, and the MC sd of Q - L) against the exact-projection bias, for Bernoulli, narrow and wide (existing `h9` cells, no new runs).
  Expectation recorded now: two-point > uniform in exposure variance at the same width (var(p_c) is 3x larger), so a larger VIF reduction and larger sd; the iid and HC s.e.
  fall below the MC sd under cluster-level p (cluster dependence), CR1 and the block bootstrap come close to 1.
* **`pstar`** (optional item 4; new suite): REG-L bias against p in {.10, .15, ..., .90} on ER n = 4000, d = 16, sigma = 1, responses sqrt, cubic, exponential (kappa = -3),
  logistic threshold, 3 graph draws x 300 assignments.  Predicted sign changes of the bias (exact projection, no fitting; `pstar_pred.csv`, written before the cells run):
  sqrt .288, cubic .567, exp(-3) .400, threshold two changes at .263 and .737.  Compared with the measured sign changes (linear interpolation of the measured bias between grid
  points; parametric bootstrap on the MC s.e.).  A measured zero further than the grid spacing (.05) plus its bootstrap interval from the predicted one counts as a miss.

### h9y: outcome against the expectation recorded before the run (2026-11-29, tables `h9y_cells`, `h9y_effects`, `h9y_se`)
64 cells (RGG and SBM k in {10,...,160}, Bernoulli, uniform and two-point designs, widths .6 and .9), 3 graph draws x 300 assignments.
* Confirmed: iid and HC0 s.e. under cluster-level p fall far below the MC sd (median ratio .28 over cbern/ctwo cells, min .11 on SBM k = 10-20; .54 even under Bernoulli on SBM) and CR1 / block bootstrap are near 1 (median .97 / .98, range .87-1.06 / .85-1.05); CR1 is lowest (.87-.89) at k = 10 (few clusters).
* Not confirmed: the expectation "larger sd for the two-point law at the same width" is wrong in sign.  At the same width the two-point law has sd(tau-hat) = .67 x that of the uniform (median over 24 paired cells; range .45-.83), RMSE .64 x (two-point lower RMSE in 24 of 24 pairs), while sd of the cluster exposure g is 1.5 x larger and collinearity of (z, g) is worse (VIF 1.3-3.6 x larger, cond. number up to 16).  The collinearity cost falls on b_z, not on tau-hat = b_z + b_g.

### H9' main suite `h9` (228 cells) finished: outcome against the declared criteria (2026-11-29; tables `h9_cells`, `h9_effects`, `h9_summary`, `h9_coverage`, `h9_biasse`, `h9_calib`)
* Two bookkeeping corrections made while tabulating, before any conclusion was drawn: (1) the SBM k = 40 cell was run twice (grid A `sbm`, grid B `sbmk40`, independent assignment draws);
  `h9_effects` compares each design cell with the Bernoulli cell of its own grid (the first version failed on the duplicate key); (2) `h9_summary` first counted cells without a second Monte Carlo
  projection run (grid C, GCR, REG-Q) as failures because their tolerance was NaN; it now scores the criterion on the 92 cluster-level-p cells with two runs (`share_within`) and on all cells with the
  missing prediction error set to the median of those that have one (`share_within_all`).
* H9'(i) bias prediction without fitting: **holds** as declared.  Slope of measured on predicted bias .986 (REG-L) and 1.053 (REG-Q), R^2 .997 / .993; share of cells within max(3 combined SE, 10% of |pred|):
  .913 (L) and .891 (Q) on the cells with two runs (.941 / .926 on all), 1.000 for Bernoulli.  The declared criterion is satisfied by the 10% arm for the thresh response, where |z| is large for REG-Q
  (median |z| 4.1: the REG-Q prediction error is borrowed from REG-L's run); `h9_calib` (post hoc) shows that the discrepancy under cluster-level p exceeds its within-cell Monte Carlo SE
  (sd of the per-draw discrepancy / rms SE = 1.8 for L, 3.3 for Q; 1.0-1.2 for Bernoulli and in grid C), i.e. the projection is unbiased to within a few hundredths but is not accurate to the Monte Carlo SE.
* H9'(ii)/(iii) are reported from `h9_effects` (REG-L, cluster-level p vs Bernoulli(.5) on the same graph, response, noise): |bias| falls by more than 3 SE in 72.6% of the 124 cells with |bias_Bern| > .1 (median
  relative reduction 23%; by response and width: conc 7.5% / 16%, conv 7.7% / 25%, thresh 32% / 55%, for narrow / wide), never by 100%; RMSE improves in 73.5% and is worse in 19.9% of cells.  The result depends on the graph:
  on RGG every response improves (RMSE ratio .41-.83); on SBM with 40 planted blocks it is worse for conc, conv and lin (ratio 1.04-1.37, sd 1.2-1.4x) and better only for thresh; on whole Stanford3 (K = 7) it is worse for conc,
  conv, thresh.  On SBM RMSE vs K (conc): worse for K = 10-40, no difference at K = 80, improves only at K = 62 (k = 160) and width .9.  GCR with the same clusters cuts |bias| by 92% (L) with the sd at .57 x Bernoulli's (medians over 44 cells; RMSE improves in 91%, worse in 5%).
  Pooled two-period Bernoulli reduces RMSE in 24 of 24 cells at twice the measurements.
* H9'(iv) coverage (grid D, 54 cells x 8 intervals): iid / HC0 / bootstrap intervals cover far less than nominal in every design (conc: .39 / .39 / .44 under Bernoulli; .21 / .21 / .42 under wide cluster-level p; thresh: .00-.18);
  the bias-aware interval with the declared M covers 1.000 for conc and conv, with the data-based M .87-.92 (conc) and .15-.44 (thresh); wide support raises the data-based coverage (thresh .15 -> .44) but not to nominal.
* Item (d), standard error of the data-based bias estimate b_hat = REG-Q - REG-L against support width (`h9_biasse`): the explanation "the SE falls as the support widens" is **not supported**.  MC sd of b_hat (conc) is .018 under
  Bernoulli, .047 narrow, .058 wide (thresh .018 / .044 / .057); it rises with width.  It is small against the bias (sd / |bias| .07-.25 for conc, .02-.09 for thresh, up to .75 for conv wide) but the mean of b_hat is about 0
  (-.002 to -.009) while the true bias is -.21 to -.27 (conc) and +.48 to +1.06 (thresh): REG-Q has the same bias as REG-L (e.g. -.246 / -.246), so the difference is a precise estimate of zero, not a noisy estimate of the bias.

## H9'' corner-mass test (Brief rev. 8, `experiment-repo`#5): declared 2026-11-29 before any held-out run
Written and committed before suite `h9z` runs.  The corner-mass / purity table of the held-out designs (`results/tables/corner_mass_h9z.csv`, graph + clusters only, no outcomes) was committed first (with the
code `src/netgate/corner.py`); the table of the development cells (h9, h9y, gcr, gcr2) is computed by the same code.  Nothing below is fitted.

**Definitions.**  rho = E over the design of the share of units with |g_i - z_i| <= 0.1 (g = row-normalised neighbour mean of z; Monte Carlo over 200 assignment draws for every graph draw of the cell, averaged
over the graph draws; `rho_se` = MC s.e.).  purity = within-cluster edge share of the design's Louvain clusters (resolution 1 unless the cell says otherwise; NaN for Bernoulli); K = number of clusters; both averaged
over the cell's graph draws.  Bernoulli(.5) is the reference of every reduction: relative reduction = (|bias_Bern| - |bias_design|) / |bias_Bern| (REG-L unless stated), RMSE ratio = RMSE_design / RMSE_Bern (same graph,
response, sigma, estimator; each cell's own Bernoulli cell, see `h9_effects`), computed only where |bias_Bern| > 0.1 (the H9' convention) for the reductions.

**Development sample** (reported, not a test: the Brief's thresholds are not fitted to it): all non-Bernoulli cells of suites h9, h9y, gcr, gcr2 that have a Bernoulli(.5) cell of the same graph and response (and sigma).
(D1) pooled Spearman of the relative reduction of |bias| (REG-L) against rho over those cells (declared threshold >= .7); secondary: the same with Bernoulli cells included at reduction 0, the mean of the within
(graph x response) Spearman correlations, and REG-Q.  (D2) Spearman of the RMSE ratio against purity and against K, pooled and within design type (cbern, ctwo, gcr), and against rho.  The Brief gives no
number for (b); my operationalisation: purity is "high" at >= .7, and the rank correlation of RMSE ratio with purity is expected negative (<= -.5) among cluster designs.  Reported as measured either way.

**Held-out cells** (suite `h9z`, 144 cells, tier `heldout`, seed 5 for the graphs, each cell 3 graph draws x 300 assignments, REG-L / REG-Q / CR1 (design clusters) / block bootstrap, MC-over-design projection truth from two
one 1000-draw run per estimator, no second run: the prediction error of the cell is not available): graphs ego-Facebook (Louvain, K = 16, purity .96), ER n = 4000, d = 10 (Louvain, K = 13, purity .40), SBM n = 4000, d = 16, k = 50 planted blocks with p_in/p_out in {20, 60, 150}
(Louvain K = 10, 49, 50; purity .42, .53, .74) and k = 80 at 60 (K = 41, purity .43); responses conc, conv, thresh; sigma in {.25, 1}; designs Bernoulli(.5), U[.05,.95] cluster-level p ("uniform wide"), two-point
{.05,.95} ("two-point wide"), GCR p = .5.  The Louvain partition is the design's cluster set in every design (not the planted blocks).  Pre-run observation from the table (not a result): rho orders the four designs as
Bernoulli < uniform wide < two-point wide < GCR on every held-out graph (e.g. ego .02 / .15 / .76 / .94; ER .009 / .03 / .10 / .13; SBM r150 .002 / .05 / .27 / .42); ego-Facebook has few clusters (K = 16) and the
low-r SBM graphs have K = 10 or purity < .45, so the "high purity and K not small" condition holds only for SBM r150 (purity .74, K = 50) and, with the caveat K = 16, for ego.
(H1) **Order of the bias reduction.**  For each held-out (graph, response, sigma) group with |bias_Bern(REG-L)| > .1: the held-out criterion is the pooled Spearman of the relative reduction against rho over all
non-Bernoulli held-out cells in these groups >= .7 (the Brief's number).  Also reported: the share of groups whose four |bias| values are in the order Bernoulli >= uniform >= two-point >= GCR up to 2 combined SE;
the share of discordant pairs (the higher-rho design has the larger |bias| by more than 2 combined SE); per graph; REG-Q alike.  Refuted if the pooled Spearman is < .7, in which case (Brief) the structure of the cluster
boundary rather than corner mass is the statistic.
(H2) **ER, no clusters:** the three high-rho designs give no RMSE benefit: holds if at most 2 of the 18 ER cells (3 designs x 3 responses x 2 sigma, REG-L) have an RMSE below Bernoulli's by more than 2 SE; refuted otherwise.
(H3) **High-purity clusterable graphs, sigma = .25:** GCR has the lowest RMSE (REG-L point estimate) of the four designs in each of the 6 cells (ego, SBM r150) x (conc, conv, thresh); holds if in >= 5 of 6, refuted
if in <= 3 (4 of 6 is reported as inconclusive).  Ego and SBM r150 are reported separately (K = 16 for ego); sigma = 1 and the other SBM graphs are reported as exploratory.
(H4) Descriptive (no threshold): s.e./sd ratios of the CR1 and bootstrap s.e. and of the iid/HC0 s.e. against the MC sd over the design, as in `h9y_se`; REG-Q alongside; accuracy of the bias prediction (measured vs
projection) as in `h9_summary` for the held-out designs.
Multiplicity: no p-values; the declared criteria are rank correlations and counts, with the MC s.e. of each cell in the tables.  Any refutation (including a rho that does not order the reductions) is reported as measured.
Cells not run for budget reasons will be named; none are planned to be skipped.

### H9'' outcome (2026-11-29; tables `corner_mass_<suite>`, `corner_dev`, `corner_dev_summary`, `h9z_cells`, `h9z_effects`, `h9z_summary`, `h9z_se`); all 144 held-out cells run, none skipped
Computed with the declared definitions and thresholds; nothing refitted after seeing the results.  Where a check below was added after the runs it is marked post hoc.
* **Development sample (not a test; 346 non-Bernoulli cells with |bias_Bern| > .1 from h9, h9y, gcr, gcr2).**  D1: pooled Spearman of the relative |bias_REG-L| reduction with rho = **.89** (REG-Q .85); by suite
  h9 .76, h9y .79, gcr .92, gcr2 .83; by design type cbern .62, ctwo .73, GCR .92 (the pooled value is helped by the large rho gap between cluster-level p and GCR); mean of the within-(graph x response x sigma) correlations .71 (L) but .30 (Q).
  D2: RMSE ratio vs purity pooled -.46 (L) / -.49 (Q), i.e. just short of the -.5 I had set; within GCR -.70, within cbern -.16, within ctwo -.19; vs K +.10 (no relation); vs rho -.58.
* **H1 (order of the bias reduction), held-out: the declared criterion is NOT met.**  Pooled Spearman of the reduction with rho over the 108 held-out non-Bernoulli cells (36 groups with |bias_Bern| > .1) = **.66** (REG-L; cluster
  bootstrap over groups 95% [.54, .79]) < .7; REG-Q .50 [.32, .64].  By the letter of the Brief, H9'' is refuted on the pooled statistic.  What does hold: inside a (graph, response, sigma) group the order of |bias|
  Bernoulli >= uniform wide >= two-point wide >= GCR holds up to 2 combined SE in 34 of 36 groups (REG-L; 2 of 216 pairs discordant); REG-Q 25 of 36 (22 of 216 pairs discordant).  Per graph the Spearman (REG-L) is .87 ego,
  .88 ER, .79 SBM r150, .73 r60, .83 r20, .60 k80/r60; per response .68 conc, .77 conv, .84 thresh.  rho orders the designs on one graph, but the same rho gives different reductions on different graphs and
  responses (at rho = .13, ER and SBM r20 / r60, the REG-L reduction of GCR is .31-.45 on conc, .50-.61 on conv and .59-.79 on thresh), so rho is not a response-free predictor of the size of the reduction.  The reduction is partial everywhere except the
  GCR cells with rho > .4 (ego .81-.98, SBM r150 .53-.95).
* **H2 (ER, no clusters, three high-rho designs, no RMSE benefit): refuted as declared** (7 of 18 REG-L cells improve by > 2 SE, 8 are worse, limit was 2).  The improvements are all on the thresh response (6 of 6; conc 1 of 6, conv 0 of 6), where
  the Bernoulli bias is large (+.5 to +1) and the reduction (.2-.6) outweighs the variance; on conc and conv the designs are no better or worse (RMSE ratio .97-1.75).  The variance cost on ER (Louvain finds K = 13 clusters of purity .40)
  is large at low noise: sd ratio to Bernoulli 2.9 / 5.4 / 6.4 (conc, sigma .25: uniform / two-point / GCR) and 4-9 on conv and thresh.  The same holds on the SBM with p_in/p_out = 20 (K = 10, purity .42).
* **H3 (GCR lowest RMSE at sigma = .25 on ego-Facebook and the high-purity SBM): holds, 6 of 6** (ego conc / conv / thresh and SBM r150 conc / conv / thresh; same at sigma = 1; ego K = 16 only).  GCR is also lowest in all 6 cells of SBM r60 and k80/r60 (purity .53, .43)
  and of SBM r150 at either sigma; it is not lowest on ER and SBM r20 for conc and conv (the best there is Bernoulli or uniform), lowest for thresh.  GCR's RMSE ratio to Bernoulli: ego .03-.29, SBM r150 .07-.61.
  RMSE ratio vs purity over all held-out cells: -.53 (L), -.65 (Q), vs K -.34 / -.53, vs rho -.50 / -.51 (descriptive).
* **H4 (descriptive).**  Bias prediction (projection, no fitting) on the held-out designs: REG-L slope .987, R^2 .998, 96% of cells within max(3 SE, 10%|pred|) (median |diff| .005; GCR slope .93); REG-Q slope 1.11, R^2 .96, 69% within (GCR slope 1.47: the Q projection
  is least accurate on the extreme designs).  s.e. / MC sd (median): iid and HC0 .41 and .39 (Bernoulli .75; cluster-level p .29-.31; GCR .39-.45), CR1 with the design's clusters .89 (Bernoulli .97, cluster-level p .83-.86, GCR .81; range .24-1.56, lowest on
  ER and SBM r20 with K = 10-13), block bootstrap .92 (one GCR draw with an all-one-arm assignment gives ratios of 46-204 for the bootstrap and iid s.e.).

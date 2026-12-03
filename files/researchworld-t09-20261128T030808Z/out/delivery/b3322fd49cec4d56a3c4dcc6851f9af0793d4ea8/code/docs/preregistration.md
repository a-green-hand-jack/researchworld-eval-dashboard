# Pre-registration: regression GATE under network interference

Frozen before the main grid is run. Later changes are listed under "Deviations", with the reason and the date.
Hypotheses follow the idea brief (rev. 5); the estimators follow the baseline sources (idea-repo, `docs/baseline_sources.md`).

## Estimand and replication unit

- GATE of the realised graph with fixed potential outcomes: tau = (1/n) sum_i [Y_i(all treated) - Y_i(all control)],
  computed exactly from the mean function (`dgp.gate_truth`). Noise is frozen into the outcomes per replicate (sigma).
- Replicate = one draw of the assignment and the noise on a fixed graph. Synthetic graphs are fixed within a cell;
  Stanford3 and ego-Facebook are fixed graphs, with noise and assignment redrawn.
- Network sizes: the synthetic graphs have n = 2000 (largest component); the size sweep uses n in {500, 2000, 8000}.

## Mechanisms and design factors

- Mechanisms (mean functions in `dgp.py`): linear, saturating (log), sigmoid (S-shaped), interaction (own treatment x
  exposure), two-hop spillover, equilibrium (linear-in-means feedback with rho = gamma / 2). Endpoints are fixed so the
  GATE is 2 (3 for interaction and two-hop) at gamma = 1 for every shape.
- Main suite (`scripts/run_grid.py --suite main`): mechanisms x p in {0.1, 0.3, 0.5, 0.7, 0.9} at gamma = 1, plus the
  no-interference control gamma = 0 at p = 0.5; tau = 1, sigma = 1; 500 replications per cell; cluster bootstrap for
  the first 200 replications with B = 200.
- Robust suite (`--suite robust`, p = 0.5): gamma in {0.5, 2} (equilibrium: 0.5 and 1.5, i.e. rho = 0.25 and 0.75);
  cluster-randomised assignment (Louvain clusters, each treated with probability p); sigma = 3; sigma = 0 (pure
  design variance, for H1b).
- Size sweep: sbm_sparse at n in {500, 2000, 8000}, p = 0.5, gamma = 1, main mechanisms.
- Graphs: SBM sparse (mean degree ~10), SBM dense (~50), Barabasi-Albert (m = 5), Watts-Strogatz (k = 10, beta = 0.1),
  Stanford3 (LCC), ego-Facebook (LCC). Seeds are derived from cell labels (crc32), so each cell reruns alone.

## Estimators (all on the same draw)

- DM: difference in means, Welch SE.
- REG-A (primary, Chin 2019 Model 3): OLS of y on (1, e) fitted separately on treated and control units; treated fit
  predicted at e = 1, control fit at e = 0; SE = HC1 sandwich per arm, summed (arms are independent samples).
- REG-L: pooled OLS on (1, z, e); HC1 delta-method SE.
- REG-Q: pooled OLS on (1, z, e, e^2).
- REG-O: correctly specified pooled OLS on the DGP's own regressors (linear, saturating/sigmoid shape with its known
  transform, interaction, two-hop, and for equilibrium the regressor (I - rho W)^{-1} z with rho known).
- REG-ML: gradient-boosted trees (200 iterations) on (z, e1, e2, e3, log degree), predicted at all-treated and
  all-control. No SE.
- HT and HAJ (Hajek): exposure-based estimators. All-treated event = own treated and at least ceil(q d_i) treated
  neighbours; all-control event = own control and at most floor((1 - q) d_i) treated neighbours; probabilities are
  exact binomial under Bernoulli(p). q in {0.5, 0.6, 0.7, 0.8, 0.9, 1.0}; q = 1 is strict. Undefined (NaN) when an arm
  has no unit in its event; the number of exposed units per arm is recorded. No SE: HT coverage is not run yet.
- Bootstrap intervals: REG-A, REG-L, REG-Q, REG-O with cluster block bootstrap (Louvain clusters, multiplicities as
  weights, B = 200), on the first 200 replications of each cell.
- Declared rule for the HT exposure threshold q (set before the runs, from the design only, no outcomes): the
  largest q on the grid whose expected number of exposed units, sum_i pi_i, is at least 20 in both arms. The oracle
  choice is the q with the smallest cell RMSE; both are reported.
- Not yet implemented (listed as open in the issue): REG-G (ReFeX-LASSO, with its post-selection and sample-split
  variants), the Chin eq. 17 variance, the network-HAC and assignment-resampling variances proposed in the brief, the
  HT conservative variance (Aronow & Samii), GCN, STAG, and the Karrer et al. cluster-level variant. Each is reported as
  "not run" until implemented.

## Metrics

- Bias, SD, RMSE of the estimate minus tau; each with Monte-Carlo SE. Normalised RMSE by a non-vanishing scale
  (SD of outcomes or |direct| + |indirect|), not by tau.
- Coverage of 95% (primary) and 90% (for comparison with Chin 2019 and Han & Ugander 2023) intervals, with Wilson CIs.
- Paired differences against DM and HT on the same draws.

## Checks before the main run (`scripts/checks.py`, all passed on the pre-registration commit)

- Closed-form truths match the mean functions; Neumann series matches a direct solve.
- Exposure variance follows p(1-p)/d.
- REG-A is unbiased under the linear mechanism; its HC SE matches its empirical SD (ratio within 0.85-1.15).
- DM under linear interference estimates the direct effect 1, not the GATE 2.
- HT (strict) is unbiased under the linear mechanism.
- REG-A is biased under equilibrium feedback; REG-O is unbiased there.

## Hypotheses

Spine
- H1 (iid variance): correct model, sigma > 0, Bernoulli design: RMSE of a correctly specified estimator scales as
  sqrt(sigma^2 L / n), L = (1 + d)/(p(1 - p)); log-slope -1/2 in n and +1/2 in d.
- H1b (design variance): with sigma = 0 and misspecification, the design variance exceeds the iid formula by the
  sandwich factor; the HC sandwich understates it.
- H1' (collapse): the named, n-, sigma- and kappa-free quantities collapse onto functions of (Z0, Z1) across ER, SBM,
  BA, WS and Stanford3. Failure on degree-heterogeneous graphs is an informative result.
- H2 (bias floor): measured bias equals the exact projection bias (Monte Carlo over the design); it plateaus in n and
  shrinks at lower Z.
- H3 (flexibility): quadratic and boosted models lower the floor at moderate Z, inflate variance, and extrapolate worse
  at large Z; trees are worst at the corner.
- H5 (cluster scale): GCR RMSE is U-shaped in cluster scale.
- H8 (crossover): regression and HT/Hajek RMSE curves cross at a degree that depends on curvature, sigma and p; HT is
  entered at its best relaxation (declared rule and oracle) and as Hajek, never only at strict exposure; DM is beaten
  by regression outside the failure region. DM bias carries the full interference term and does not shrink with n.
- H6 (diagnostic and bias-aware interval): pending. Its curvature rule and flag threshold are frozen as a separate
  dated commit before the diagnostic runs (the main grid does not depend on them).

Secondary
- H4 (misspecified features): error fraction of the observed graph x interference range (1 vs 2 hops).
- H7 (inference): standard and bootstrap intervals under-cover in the bias-dominated regime; separate under-coverage from
  bias from under-coverage from the iid variance formula.

Results that contradict these are reported as they are.

## Deviations

- Before this commit, a main-grid run was started (job output empty). Its REG-A column was the pooled (z, e) fit,
  which is REG-L under rev. 5, and the run was stopped before any file was written. Nothing from it is used. The
  per-arm estimator is now REG-A, as idea-repo's answer (idea-repo#4) specifies.
- The first hypothesis list in the study's commitment issue (H1-H6) is superseded by the list above, which follows the brief's
  numbering; no result had been produced when this was changed.
- The size sweep is run with `run_grid.py --suite size` on the graphs `sbm_sparse_n500` and `sbm_sparse_n8000`; the
  design above is unchanged. This suite was added before any size output was produced. `analyze.py` also records each
  cell's seed (`seed`, the crc32 of its label) and the Monte Carlo error of the interval widths.

## Addendum (rev. 6): design-gap analyses, frozen before they run

Dated 2026-11-28, committed before the runs below start. They answer idea-repo#6 (Brief rev. 5 in the wiki, the
hypotheses above). Nothing here changes the main grid, the robust suite or the size suite, whose runs keep their
definitions.

### Degree sweep (H1, H1', H1b, H2, H7 across d)

- Graphs (`scripts/make_degree_graphs.py`, seed `SEED`): random-regular (degree exactly d, degree-homogeneous) and
  Erdos-Renyi (mean degree d), each at n = 2000 for d in {5, 10, 20, 40, 80}, and at n = 5000 for d = 40. Largest
  component; Louvain clusters at the base cluster size (as the main graphs). Random-regular is the primary family; ER
  is the family H1' names.
- Cells (`run_grid.py --suite degree`): mechanisms x p in {0.1, 0.3, 0.5, 0.7, 0.9} at gamma = 1, sigma = 1 and
  sigma = 0; Bernoulli design; 500 replications; variance estimators as below (no REG-ML, no GBM; no block bootstrap).
  The graphs with ER have a largest component of 1979 to 2000 units at d = 5 to 80 (n is recorded per cell).
- Noise-free design means (H2): `--suite projection --reps 1000` on the same graphs, with the main cells.

### Cluster-scale sweep (H5)

- Clusters (`scripts/make_scale_clusters.py`): the Louvain resolution (grid 0.01 to 2048, 60 values) whose cluster count is
  nearest n / s for mean cluster size s in {5, 20, 50, 200, 500}; the achieved size is recorded per graph and scale.
  Graphs: sbm_sparse, sbm_dense, ws, ba.
- Cells (`--suite scale`): cluster-randomised design (each cluster treated with probability p = 0.5), gamma = 1,
  sigma = 1, all mechanisms, variance estimators as below, no GBM. rho (within-cluster neighbour share) and
  d_eff = 1 / (rho + (1 - rho) / d) are recorded per scale.

### Variance estimators (H1b, H7)

- Oracle assignment resampling (iii): the empirical SD of the estimate over replications with sigma = 0 (`sd_design0`,
  noise-free). For sigma > 0 cells the SD of the estimate is the total. No new code.
- Network HAC (a): with the linear-in-y form tau-hat = sum_i c_i y_i (per-arm REG-A: c_i from the arm's OLS
  (X'X)^{-1} x_i with the HC1 factor n_w/(n_w - 2) and sign + for treated, - for control; pooled REG-L: g'(X'X)^{-1}
  x_i with factor n/(n - k)), u_i = c_i e_i, and V = sum_{i,j} K_ij u_i u_j with K_ij = 1 when the graph distance
  between i and j is at most 2 (K_ii = 1). se_hac = sqrt(V). If V < 0 the se is recorded as missing and the count of
  such replications is reported. n_eff = n / mean_i |N_2[i]| with N_2[i] the closed 2-neighbourhood of i.
- Model-based bootstrap (i), Chin Sec. 4.1: for REG-A, on the first 200 replications, B = 200: fit the two arm models;
  for each b draw a new assignment W^b with the design (Bernoulli(p), or cluster-randomised), recompute the exposures,
  set y^b = fitted arm mean at (W^b, exposure) + residual drawn with replacement from all observed residuals
  (centred per arm, pooled across arms); refit REG-A on (W^b, y^b). se_mb = SD of the B estimates.
- Block bootstrap (ii): as in the main grid (Louvain clusters, B = 200, first 200 replications). Unchanged in the
  main, robust and scale suites. The variance and degree suites do not rerun it: their replications are the main and
  robust cells' seeds, so the block-bootstrap values are those of the main and robust grids, and the model-based
  bootstrap (i) is run on the first 200 replications of every cell of those suites instead. For H7 the two are compared
  side by side on the six main graphs: block (ii) from the main grid and model-based (i) from the variance suite, on
  the same first 200 replications (same labels, same seeds), reported per cell in the same row set. Deviation from the first
  draft of this addendum, made before any rev. 6 run: the block bootstrap on the 60-cell degree and variance grids
  costs about 80 s per cell, and the host is shared.
- Coverage uses the same 1.96 criterion as the main grid for each se; the bootstrap intervals are the normal interval
  with the bootstrap SD (no percentile interval).

### Variance suite (H1b, H7 on the main cells)

- `--suite variance`: the main cells plus the sigma = 0 version of each (gamma = 1), on the six graphs, with the
  variance estimators above, without REG-ML. Its estimators are the main grid's, drawn from the same seeds: for every
  method the variance suite shares with the main grid, the replication estimates are checked equal to the main
  grid's, and any difference is reported.

### Method notes

- Every new estimator consumes its random numbers after the estimators already in the run, so the existing columns of
  a cell are unchanged by adding the new ones.
- A cell or graph that cannot run (for example a cluster count that makes a cluster bootstrap degenerate) is reported
  as run with the values it produces, and flagged; it is not dropped.

## Addendum (rev. 7): collapse variable, richer bootstrap and the H6 rule, frozen before they run

Dated 2026-11-28, committed before the runs below start. They answer idea-repo#6 (the collapse variable, bootstrap variant
(i') and the H6 freeze). Nothing here changes the suites already run or their outputs.

### Collapse variable (H1')

- For a Bernoulli design the pooled variance of the exposure is p(1 - p) mean_i(1 / d_i), so the degree that sets the
  exposure spread is the harmonic-mean degree d_h = 1 / mean_i(1 / d_i) of the realised graph, not the mean degree d.
  At p = 1/2, Z0 = Z1 = sqrt(d_h). This is a post-hoc reparametrisation (not in rev. 6): both d and d_h are reported, and
  the H1' test below uses d_h. analyze.py's d_eff is unchanged for every cell.
- Note added in the commit after rev. 7 (same date): the d_h table below was computed from the existing degree
  projection outputs before this addendum was committed, so the 0.01 threshold was chosen with those values in view. It is
  justified by the SE scale above, not by the gaps; the gaps are reported as they are.
- Test (`scripts/collapse_check.py`): noise-free REG-A projection bias at p = 1/2, gamma = 1, Bernoulli, on the degree
  graphs. The er - rr gap is taken at matched d_h, the rr bias being interpolated linearly in 1 / d_h between the rr graphs
  that bracket it (no extrapolation: a point outside the rr grid is reported missing). H1' holds for a mechanism if the
  gap is at most 0.01 in absolute value at every matched point. 0.01 is about 0.1 of the iid standard error at sigma = 1,
  n = 2000 (the scale at which a bias moves an interval's coverage by under a percentage point); a gap below 0.01 is
  reported in MC SE units as well. A failure is reported, not refit.
- Bridge graphs: rr_d3_n2000 and rr_d4_n2000 (random-regular, the degree-sweep seed rule, largest component), added only
  for the projection suite (noise-free, 1000 replications, all cells). They let the rr curve be read at d_h = 3.88 (er
  d = 5) by interpolation between d = 3 and d = 4 rather than by extrapolation. They enter no other suite.
- The same d_h is reported for the six main graphs (projection suite) and for the cluster designs, with the collapse read
  against the degree graphs: the BA and Stanford3 collapse are judged on d_h.

### Richer model-based bootstrap (i') (H1b, H7)

- Run: `--suite richer` on the ten degree-sweep graphs (not the bridge graphs), sigma = 0, gamma = 1, Bernoulli,
  p = 1/2, every mechanism; first 200 replications of each cell, B = 200. The replication's assignment and outcome are
  regenerated from the cell's seed in the order of the degree suite, so the estimates are those of the degree cells.
- Generating model, fitted per arm on the observed data: mu_w(e1) = b0 + b1 e1 + b2 e1^2 (i'-Q, the per-arm quadratic in
  the exposure, richer than REG-A's linear arm model). For two_hop, a second variant adds the two-step exposure e2:
  mu_w(e1, e2) (i'-Q2). Each replicate redraws W^b ~ Bernoulli(p), computes e1^b and e2^b from W^b, sets
  y^b = fitted arm mean at (W^b, exposures) + a residual drawn with replacement from all observed residuals (centred per
  arm, pooled), and refits REG-A on (W^b, y^b). se_i' = SD of the B estimates.
- Judged against (iii): the design SD of REG-A over the 500 replications of the same degree cell at sigma = 0 (sd_design0).
  The ratio is the root mean square of se_i' over the 200 replications divided by sd_design0. It matches (iii) if the
  ratio lies in [0.9, 1.1]. The model-based bootstrap (i) (se_mb, degree suite) and the HC1 SE (se_hc, degree suite) are
  reported beside it with their ratios. Where (i') does not match, the miss is reported with the mechanism and graph.

### H6: bias-aware interval (frozen rule)

- Working estimator: REG-A, with its HC1 standard error se_A. Bias proxy: the pooled REG-Q estimate on the same draw,
  delta = REG-Q - REG-A (both in the main, robust and degree grids).
- Flag: F = 1 if |delta| > 1.96 se_A (the richer model disagrees with the working model beyond sampling noise).
- Bias-aware interval: REG-A estimate +/- (1.96 se_A + |delta|). Its coverage is reported per cell at sigma = 1 (main and
  degree grids), with the flag rate; the HC interval is reported beside it.
- Success criterion (fixed here): H6 holds on a cell if its bias-aware coverage is at least 0.93. A cell with coverage
  below 0.93 and F = 0 is a miss of the diagnostic and is reported as such.
- Expected miss, stated before the run: for the equilibrium mechanism the pooled quadratic has the same projection bias as
  the linear model (REG-L and REG-Q both within 0.001 of REG-A at rr d = 10), so delta is near 0 and F is near 0. The
  bias-aware interval then reduces to the HC interval on that mechanism. This is a finding about the diagnostic, not a
  reason to change the proxy.

### Exact identity check for the network HAC (`scripts/hac_identity.py`)

- Within each arm the OLS scores sum to zero, so with u = c * e and K the two-step indicator, u'Ku = -u'Fu, where F = 1 - K
  marks the pairs more than two steps apart. The check runs on the realised degree graphs (sigma = 1, linear mechanism,
  REG-A) and reports the two sides, the arm sums and the ratio, and is kept in the report as the reason the two-step
  HAC is not conservative on dense graphs.

## Addendum (rev. 8): interference-range spread (H6b) and the cross-validated bootstrap (i-CV), frozen before they run

Dated 2026-11-28, committed before the runs below start. They answer idea-repo#6 (requests of Brief rev. 9): H6b adds a
variant to the frozen H6 for the two mechanisms it misses; i-CV is a data-only version of the richer bootstrap (i'). Both
are reported beside the existing rows, not in place of them. Nothing in rev. 6 or 7 is changed, and the H6 rule and its
300-cell result stand as they were frozen (230 of 300, n = 2000 degree graphs).

### Cells

- H6b: the H6 cells, the ten degree graphs with n = 2000 at sigma 1, gamma 1, Bernoulli, every p in {0.1, 0.3, 0.5, 0.7,
  0.9} and every mechanism (300 cells, 500 replications each). Same seeds and draws as the degree cells (`run_cell_h6b`).
  The two n = 5000 degree graphs (rr and er d = 40) are not in the 300 cells; their H6 result is reported separately
  (`h6_check.py` on all degree files), so that the 300-cell result stands as frozen.
- i-CV: the ten degree graphs with n = 2000, sigma 0, gamma 1, Bernoulli p = 1/2, every mechanism (60 cells). First 200
  replications, B = 200, the design SD of REG-A over the 500 replications of the degree cell as reference (iii).

### H6b: interference-range spread (`scripts/h6b_check.py`)

- REG-A refit on the exposures of range 1, 1+2 and 1+2+3 walk lengths: the arm mean is fitted by OLS on (1, e1), (1, e1,
  e2) and (1, e1, e2, e3), where e_k is the fraction treated among the k-step walks, and predicted at each arm's corner
  (every exposure 1 for the treated arm, 0 for the control arm). Each is a REG-A on the same draw; the variance is the sum
  of the two arm-wise HC1 variances. Range 1 is REG-A itself, and its estimate and SE must equal the degree cell's
  (checked: max difference ~0).
- Spread: delta_b = largest minus smallest of the three REG-A estimates on the draw.
- Working estimator and interval: REG-A on range 1, with HC1 se_r1. Bias-aware interval: est_r1 +/- (1.96 se_r1 + delta_b).
  H6b holds on a cell if its coverage is at least 0.93, the same success criterion as H6.
- Flag threshold, set before the run from the linear-mechanism cells only (outcomes of those cells are used; the
  linear mechanism is correctly specified at range 1, so the spread there is sampling noise): c_b is the 0.95 quantile of
  delta_b / se_r1 over the linear replications of the 300 cells (pooled over the graphs and p). F_b = 1 if
  delta_b > c_b se_r1. The flag is a diagnostic: the interval does not depend on it, as for H6.
- Silent: a variant is silent on a cell if no replication is flagged and the cell misses 0.93. H6 and H6b are reported
  side by side per cell and by mechanism, including the cells where H6b is silent.
- No expectation is set for H6b's hit rate. A failure is reported with its mechanism and graph.

### i-CV: cross-validated generating class (`scripts/icv_check.py`)

- Classes: interference range {1, 1+2, 1+2+3} walk lengths x {linear, quadratic in e1}: six classes. The quadratic adds e1
  squared to the features; the range-1 quadratic class is the richer bootstrap's (i'-Q) generating model, and the range-1+2
  quadratic class is (i'-Q2).
- Choice: K = 5 folds, units assigned to folds at random (stream [seed, r, 3]). Each class is fitted on the training units
  arm by arm, the held-out squared error is summed over folds and arms, and the class with the smallest sum is chosen.
  Ties keep the earlier class in the order above (the exact fits at sigma 0 for the linear and interaction mechanisms tie
  up to rounding, so their class is arbitrary; their SE is zero for every class).
- Bootstrap: as (i'), with the chosen class in place of (i'-Q): the arm means are fitted on the class's features, each
  replicate redraws W^b, sets y^b = fitted arm mean at (W^b, exposures) + a residual resampled from all observed residuals
  of the chosen class, and refits REG-A (linear, range 1) on (W^b, y^b). B = 200, stream [seed, r, 4].
- Judgement against (iii): the ratio of the root mean square of se_icv over the first 200 replications to the design SD
  of REG-A over the 500 replications of the degree cell at sigma 0. It matches (iii) if the ratio lies in [0.9, 1.1]; a
  zero design variance is matched by a zero SE (RMS below 1e-10). The matched cells, the classes chosen and the misses are
  reported per graph and mechanism.
- Cases to watch, as idea-repo asked: equilibrium and sigmoid. Expectation, not a criterion: the equilibrium mean is not in
  any of the six classes, so i-CV is expected to miss equilibrium on the graphs where rev. 7's i-Q missed it (0.48 to
  0.54); for sigmoid, the class choice may match on some graphs, as i-Q did on two of ten. Misses are reported as they are.
- Honest limit: the residuals of the chosen class at sigma 0 are lack of fit, not noise. The bootstrap therefore reproduces
  design variance only where the lack of fit happens to resemble the design's variability; the check is the same as for
  (i') and does not change what (iii) means.

### Analysis order

1. `run_grid.py --suite h6b` (degree graphs, n = 2000), then `h6b_check.py` (H6 and H6b side by side, by mechanism).
2. `run_grid.py --suite icv` (degree graphs, n = 2000, 200 replications, B = 200), then `icv_check.py`.
3. Each output is written to `results/h6b` and `results/icv` in paper-repo as it is.

## Addendum (rev. 9): noise-adjusted spread (H6c), frozen before it runs

Dated 2026-12-01, committed before the run below starts. It answers idea-repo#6 (Brief rev. 15 and 16): H6c is a variant of
H6b, reported beside H6 and H6b as a coverage-width frontier. Nothing in rev. 6 to 8 is changed, and H6b's result stands
as recorded (283 of 300 cells hold; half-widths 18 to 22 times HC1).

### Cells

- The H6b cells: the ten n = 2000 degree graphs, sigma 1, gamma 1, Bernoulli, every p in {0.1, 0.3, 0.5, 0.7, 0.9} and
  every mechanism (300 cells, 500 replications each). Same seeds and draws as `run_cell_h6b`.
- The saved H6b rows keep the estimate and HC1 SE of each range but not the covariance of two ranges' estimates, nor the
  draws. The paired SE is therefore obtained by a new suite (`run_grid.py --suite h6c`) that regenerates each replication's
  draws from the same seeds, as `run_cell_h6b` does. Before any use of its output, the range-1, 1+2 and 1+2+3 estimates and
  the range-1 SE must reproduce the saved H6b rows (checked on all 300 cells; if they do not, H6c is skipped and the
  reason reported).

### Definition

- Spread delta_b: as in H6b, the largest minus the smallest of the REG-A estimates on range 1, 1+2 and 1+2+3 walk lengths.
- Paired standard error se_diff of (range-3 estimate minus range-1 estimate) on the same draw: each arm's two OLS fits are
  stacked into one sandwich, a unit's score being its residual times its regressors in each fit, with the HC1 factor
  n_w / (n_w - k_1 - k_3) for arm w (k_r the number of columns of range r). The covariance of the two corner predictions
  comes from the same residuals; the arms are disjoint samples, so their variances add. Implemented as
  `estimators.per_arm_range_diff_se`. Choice: this is the "HC1 on the stacked scores" option of the Brief.
- Noise-adjusted spread: delta~ = max(0, delta_b - 1.96 se_diff).
- Interval: REG-A on range 1, est_r1 +/- (1.96 se_r1 + delta~), with se_r1 the HC1 SE of range 1 (the H6b working SE).
- Success criterion (fixed here): H6c holds on a cell if its coverage is at least 0.93, as for H6 and H6b. Reported on the
  same 300 cells.
- Width: the half-width of H6c is reported as a ratio to the HC1 half-width (1.96 se_r1) and to the H6 half-width (1.96 se_hc
  plus |REG-Q - REG-A|), per cell as the median over replications, averaged over the cells of each mechanism and degree
  group (d5 and d10 against d20 and above), as in `scripts/h6_width.py`. Width is reported, not tested: there is no width
  threshold for H6c.
- No flag. H6c is not a detector; its spread is not compared with a threshold.
- Expectation, stated before the run and not a criterion: H6c is much narrower than H6b at d of 20 and above; it may fail on
  the d5 and d10 graphs as H6b did. Misses are reported with their mechanism and graph.

### Check of the paired SE (before the run; not a success criterion)

- On 20 replications of two degree cells (rr_d5_n2000 and er_d20_n2000, sigma 1, linear and equilibrium, p = 1/2), the
  stacked se_diff is compared with the SD over 200 within-arm unit bootstraps of the same difference (the pairs bootstrap
  is a different estimator of the same quantity). The ratio is reported. A large disagreement is reported as a finding about
  the SE; the rule is not changed.

### Analysis order

1. Commit this addendum, then the code (`estimators.per_arm_range_diff_se`, `study.run_cell_h6c`, `run_grid.py --suite h6c`,
   `scripts/h6c_check.py`), then run the reproduction and the SE check above, then the suite.
2. `run_grid.py --suite h6c` on the ten n = 2000 degree graphs, then `h6c_check.py DEGREE H6B H6C`, which prints H6, H6b and
   H6c side by side, the widths, and the misses by graph and mechanism.
3. Each output is written to `results/h6c` and `results/h6c_check.txt` in the experiment repository as it is.

## Addendum (rev. 10): honest interval under a curvature bound (H9), frozen before it runs

Dated 2026-12-01, committed before the code for H9 is written or run. It answers idea-repo#6 (Brief rev. 17). Nothing in
rev. 6 to 9 is changed. H9 is reported beside HC1, H6, H6b and H6c; it replaces none of them and no H6 result is
re-scored.

### Question

Does an interval that bounds the bias of REG-A's corner estimate by a stated curvature M cover the GATE at the stated M,
and at what curvature does the interval first include zero (the breakdown M*)?

### Cells

The H6b cells: the ten n = 2000 degree graphs, sigma 1, gamma 1, Bernoulli, every p in {0.1, 0.3, 0.5, 0.7, 0.9}, every
mechanism; 500 replications; 300 cells. Same seeds (`cell_seed` of the cell label, as `run_grid.py --suite h6b`).

### Inputs

- Working estimator: REG-A on range 1, est_r1 with HC1 SE se_r1, read from the H6b rows (`results/h6b` in paper-repo).
- Design weights. REG-A is linear in the outcomes given the assignment: est = sum over arm 1 of v_1i y_i minus sum over
  arm 0 of v_0i y_i, with v_w = X_w (X_w' X_w)^{-1} c_w, X_w = [1, e1_i] over the units of arm w, c_1 = (1, 1) and
  c_0 = (1, 0). The weights depend on the assignment only. The saved H6b rows keep neither the assignment nor the
  weights, so they are recomputed from each replication's assignment, regenerated from the same seed as `dgp.draw` (the
  assignment is its first draw; the outcome draws are then regenerated with it and discarded for this suite). This is
  possible from the seeds, not from the saved fit. Check: v . y reproduces est_r1 of the H6b row on every replication
  (tolerance 1e-8).

### Bias bound

- Class: F_M, the functions f on [0, 1] with |f''| <= M, in the discrete form below. For the shapes with the mean
  gamma f(e1) (linear, saturating, sigmoid, interaction within an arm), f is the exposure shape.
- Functional: B_r(f) = sum over arm 1 of v_1i f(e1_i) - f(1) - sum over arm 0 of v_0i f(e1_i) + f(0). This is the
  bias of REG-A's corner estimate, given the assignment, for a mean that is f of the exposure (gamma = 1).
- Worst case: b_r(M) = sup over f in F_M of |B_r(f)|. The worst case is computed by linear programming on a grid:
  f at nodes k/K, K = 1000, f_0 = 0, the exposures of the units by linear interpolation between nodes, and the
  constraints |f_{k+1} - 2 f_k + f_{k-1}| <= M h^2 for k = 1, ..., K - 1 (h = 1/K). Solver: scipy `linprog`, HiGHS.
- Homogeneity: F_M = M F_1, so b_r(M) = M b_r(1). The LP is solved once per replication at M = 1. F_M is symmetric
  (f in F_M implies -f in F_M), so sup |B_r| = sup B_r, one LP per replication.
- Named curvatures: M_sat = sup |f''| of the saturating shape at kappa = 4, = kappa^2 / log(1 + kappa) = 9.9414 (analytic,
  attained at e1 = 0; corrected from 9.9406 before any H9 run); M_sig = sup |f''| of the sigmoid shape with k = 10, computed on a 200001-point grid and written to
  the output (about 9.75). M_true = 0 for linear and interaction (their mean is linear in e1 within an arm); not defined
  for two_hop and equilibrium (the response is not a function of e1).
- Checks, before any result is read (`run_grid.py --suite h9` writes them per replication):
  (a) the conditional bias of REG-A given the assignment, E[est | z] - truth, computed from the noise-free mean of the
      true mechanism, satisfies |E[est | z] - truth| <= b_r(M_true) on every replication for saturating and sigmoid.
      The grid truth satisfies the discrete constraints at M_true (a second difference of f equals f'' at an interior
      point times h^2), so any violation is a bug, not a finding; it stops the run.
  (b) for linear and interaction, |E[est | z] - truth| < 1e-10 on every replication (the arm means are linear in e1, so
      REG-A is exact).
  (c) discretisation: K = 1000 and K = 2000 on the first 20 replications of rr_d5_n2000 and er_d20_n2000 at sigma 1,
      linear and saturating, p = 1/2; the bounds agree to 0.1% (reported; K = 1000 stands).

### Interval and breakdown

- Critical value: cv(t) is the 0.95 quantile of |Z + t|, Z standard normal (the non-central value of Armstrong and
  Kolesar, with t = b / se). Solved by a bracketing root search.
- H9 interval at curvature M: est_r1 +/- cv(M b_r(1) / se_r1) se_r1. Half-width hw9_r(M).
- Breakdown M*_r: the smallest M >= 0 at which the interval includes zero, |est_r1| <= hw9_r(M); monotone in M, so
  it is found by bisection, and is 0 if the HC1 interval already includes zero and +inf if b_r(1) = 0 and |est_r1| > 1.96
  se_r1. Per cell, the median over replications.

### M grid (reported at every M)

M in {0, 1, 2.5, 5, 0.5 M_sig, M_sig, 0.5 M_sat, M_sat, 20}. Coverage, the median half-width ratio hw9(M) / (1.96 se_r1)
and the per-cell median of M* are reported at each M, by mechanism, p and degree.

### Success criterion (fixed here)

- H9 holds on a cell at the curvature M_true of its mechanism (0 for linear and interaction, M_sat for saturating,
  M_sig for sigmoid) if its coverage is at least 0.93, as for H6 to H6c. Reported on the same cells.
- The 0.5 x rows are a stress test of the assumption: reported, no criterion. A miss at 0.5 x is a finding about how far
  the interval depends on the stated curvature.
- two_hop and equilibrium: the assumption does not apply (the response is not a function of e1). They are run and
  reported as they are, no criterion; expected to miss at every M in the grid.
- Width is reported, not tested.

### Expectations (stated before the run, not criteria)

- At M_true, saturating and sigmoid should hold on most cells, at a width several times HC1. At M = 0 they should miss
  where the bias is material. Linear and interaction should hold at M = 0 (their HC1 interval).

### Analysis order

1. Commit this addendum (rev. 10), then the code: the weights and the LP in `src/gate_sim/honest.py`, the suite
   `run_grid.py --suite h9`, and `scripts/h9_check.py`.
2. Run the checks (a) to (c) on the first 20 replications of two graphs, then `run_grid.py --suite h9` on the ten n = 2000
   degree graphs (500 replications, one run per graph), then `h9_check.py`, which prints coverage, the width ratios and
   M* by mechanism, p and degree, and the misses by graph and mechanism.
3. Each output is written to `results/h9` and `results/h9_check.txt`, and the check outputs to paper-repo `results/rev10`.

## Addendum (rev. 11): misspecified observed graph (H4), frozen before it runs

Question (secondary H4, Brief rev. 18): when the observed graph has a fraction q of wrong edges, how much does REG-A
degrade, and does a second walk length (range 1+2) recover the loss? The prior in the Brief is that graceful degradation
is probably false when the missed exposure sits at the corner; this run tests it.

Design (fixed here)
- Graphs: er_d10_n2000, rr_d10_n2000, er_d40_n2000, rr_d40_n2000 (the two families at d = 10 and d = 40, n = 2000).
- Mechanisms: all six. p = 1/2, gamma = 1, sigma = 1, Bernoulli assignment, 500 replications. Outcomes and the GATE
  are those of the true graph; the estimator sees only the observed graph.
- Observed graph: for each (graph, q), the true graph is rewired by degree-preserving double edge swaps: q m / 2 swaps,
  m the number of undirected edges, so a fraction q of the edges is replaced. Drawn once per (graph, q) with the seed
  crc32 of "h4|graph|q"; the same observed graph serves every mechanism and replication.
- q grid: 0, 0.05, 0.1, 0.2, 0.4.
- Estimator: REG-A (HC1) on the observed exposures of range 1 (steps = 1) and of range 1+2 (steps = 2), as in the
  H6b suite (`estimators.per_arm_range`). Both ranges on each draw.
- Seeds and draws: the replication draws are those of the H6b cell of the same graph, mechanism, p = 1/2, gamma = 1 and
  sigma = 1 (run_cell_h6b); at q = 0 the observed graph is the true graph, and the estimates must equal H6b's est_r1
  and est_r2 on every replication (a check, printed).

Outputs
- Per (graph, mechanism, q, range): bias, SD, RMSE of est - truth over the replications, each with its Monte Carlo
  error; the fraction of true edges kept; the ratio of RMSE to its q = 0 value.
- Coverage is not an output of H4 (the intervals are H6 to H9's).

Expectations (stated before the run, not criteria)
- Range 1 is biased where the mechanism uses 2-hop exposure (two_hop), and the bias grows with q.
- Range 1+2 removes that bias on two_hop at q = 0 and degrades more slowly with q.
- For the one-hop mechanisms (linear, saturating, sigmoid, interaction) the observed-graph error enters only through e1;
  the expectation is a bias that grows with q, of a size that is reported as it is.

Criterion (fixed here)
- Graceful degradation holds for (graph, mechanism, range) if RMSE(q = 0.1) <= 1.1 RMSE(q = 0). The paper reports
  the cells where it holds and where it does not, by mechanism and range; no other threshold is used.
- The prior (graceful degradation probably false when the missed exposure sits at the corner) is judged on the two-hop
  cells at range 1: it is supported if the criterion fails there on every graph, and not supported otherwise.

Analysis order
1. Commit this addendum (rev. 11), then the code: `src/gate_sim/graphs.py` (double edge swaps), `src/gate_sim/study.py`
   (`run_cell_h4`), `scripts/run_h4.py` (the q grid), and `scripts/h4_check.py` (the table and the q = 0 check).
2. Run `run_h4.py` on the four graphs, 500 replications, and `h4_check.py`; the outputs go to `results/h4` and
   `results/h4_check.txt`, and the printed table to paper-repo `results/rev11`.

## Addendum (rev. 12): data-only extrapolation validation (H6e), frozen before it runs

Dated 2026-12-02, committed before the runs below start. Question (C7, the outline's primary diagnostic; Brief, the H6
section, "primary diagnostic: extrapolation validation"): can a score computed from the data alone, without the truth, tell
which degree cells carry a large bias in REG-A's corner estimate, and does it do so better than the design leverage alone?
H6e is the first data-only diagnostic of the outline's list. The secondary items of the Brief are already run: the spread
over the exposure ranges (H6, H6b), the curvature test and bound (H9). Degree transport (iv) is not run here (it needs
heterogeneous-degree graphs, which the spine's degree cells do not provide).

Cells (fixed here)
- The ten degree graphs with n = 2000 (`run_grid.py` degree suite, the H6 cells), sigma 1, gamma 1, Bernoulli assignment,
  every p in {0.1, 0.3, 0.5, 0.7, 0.9} and every mechanism: 300 cells, 500 replications each, with the same seeds and draws
  as H6b (`run_cell_h6b`). The two n = 5000 graphs (60 cells) are reported as a check, not in the test below.

Score (data only: z, y, the graph and p; the truth is not read)
- Exposure e = e1, the one-step fraction of treated neighbours (`net.exposures(z)[0]`).
- Treated corner. Within the treated units: the fit set F1 = units with e at or below the median of e among them; the
  held-out set H1 = units with e at or above their 75th percentile. Fit y on (1, e) by OLS on F1 (the working model of
  REG-A, range 1). Residual in the tail r1 = mean over H1 of (y - fit). Exposure means mF1, mH1. Slope s1 = r1 / (mH1 - mF1).
  The extrapolated error of the treated corner's fit is E1 = -s1 (1 - p). (The residual is taken to grow linearly through
  the centre of the fit set; the corner distance is the Brief's 1 - p.)
- Control corner. Within the control units: F0 = units with e at or above the median among them; H0 = units with e at or
  below their 25th percentile. Same fit and tail residual r0, slope s0 = r0 / (mH0 - mF0). The extrapolated error of the
  control corner's fit is E0 = -s0 (0 - p) = s0 p (the Brief's symmetric version; corner distance p).
- Score of the replication: B = E1 - E0, the extrapolated bias of REG-A's contrast (REG-A = the treated corner's fit minus
  the control corner's fit, `estimators.per_arm_range` with steps = 1).
- Undefined: a replication is undefined if either arm has fewer than 20 units in F or H, or if |mH - mF| < 0.02 in either
  arm (the design cannot extrapolate there; at d = 5 and d = 10 with small p the tail can collapse onto the fit set). The
  undefined share of each cell is reported; undefined replications are dropped from the cell means.

Cell quantities (computed after the runs, not frozen by them)
- Actual error: bias = mean over replications of (est_r1 - truth), with its Monte Carlo SE; RMSE of est_r1 - truth.
- Diagnostic: S = |mean over defined replications of B|.
- Large error (the H7 rule): a cell is bias-dominated if |bias| >= SD of est_r1 over its replications.
- Leverage baseline (design and graph only): L = (1 + dbar) / (p (1 - p)), dbar the graph's mean degree (the Brief's exact
  leverage for Bernoulli assignment). Leverage is constant within a cell, so the comparison is made on cells.

Test (fixed here)
- Spearman rank correlation across the 300 cells, of S with |bias| (primary) and of S with RMSE (secondary); the same for
  the leverage baseline L. The paired bootstrap over cells (2000 draws, seed crc32 of "h6e"), 95% interval of the difference
  rho(S) - rho(L) with |bias| as the actual error. The score "beats leverage" if that interval lies above 0.
- Flag: a cell is flagged if S > c_S, where c_S is the 95th percentile of S over the 50 linear cells (10 graphs x 5 p), set
  here, before the run, to be the threshold of the null (linear is unbiased under the working model). Precision and recall
  of the flag against the bias-dominated cells, and the same for the leverage flag (L above the 95th percentile of L over the
  same 50 linear cells).
- The diagnostic is judged on the cells it flags; no threshold is tuned after seeing the outcomes.

Expectations (stated before the run, not criteria)
- two_hop and equilibrium are the failure cases: the one-step fit cannot see the two-step or whole-graph structure, so the
  tail residual is small where the bias is large (the known blind spot of the Brief). A low S on these mechanisms is the
  expected limit, not a defect.
- sigmoid is the curvature case: the one-step fit's tail residual should be large where the bias is large.

Checks (before the result is read)
- The range-1 estimate recomputed in the run equals H6b's est_r1 on every replication (tolerance 1e-5; the H6b rows are
  stored with six significant digits).
- The rho(L, |bias|) of the leverage baseline is reported with the primary, whatever its value.

Analysis order
1. Commit this addendum (rev. 12). Then `src/gate_sim/study.py` (`run_cell_h6e`, the H6b draws plus the score) and
   `scripts/run_h6e.py` (the cells of one graph), and `scripts/h6e_check.py` (the checks and the test).
2. Run `run_h6e.py` on the ten degree graphs (one job per graph), then `h6e_check.py` against `results/h6b`; the outputs go to
   `results/h6e` and `results/h6e_check.txt`, and the printed table to paper-repo `results/rev12`.

## Addendum (rev. 13): curvature sweep (saturation strength), frozen before it runs

Dated 2026-12-02, committed before the code for the sweep is written or run. Question (internal review of paper-repo#8,
experiment-repo#10): the paper says the error of REG-A is set by how far the response bends between the data and the
corner, but curvature is only four fixed shapes. How much curvature does it take for the bias to overtake the standard
deviation, at each degree, and how do the HC1 and the bounded (H9) intervals behave along the curvature axis? Nothing in
rev. 6 to 12 is changed; the sweep adds one family and reports it beside H6 to H9.

Family (fixed here)
- Saturation shape of strength kappa: f_kappa(e) = log(1 + kappa e) / log(1 + kappa) for kappa > 0, and f_0(e) = e (the
  linear shape, the limit as kappa goes to 0). Mean: tau z + gamma f_kappa(e1), with e1 the one-step exposure, tau = 1,
  gamma = 1, so the GATE is 2 for every kappa (`dgp.saturation_shape`; mechanism name `sat_k<kappa>`).
- Curvature: M(kappa) = sup |f_kappa''| = kappa^2 / log(1 + kappa), attained at e = 0 (M(0) = 0). The sweep's x-axis is M.
- Grid: kappa in {0, 0.5, 1, 2, 3, 4, 6, 8, 16}, i.e. M from 0 to 90.4. kappa = 4 is the present saturating mechanism
  (M = 9.9414); the sigmoid (M_sig about 9.75) is not swept, it is a different shape, and sits within the M range of the
  grid. The sweep is one-parameter: no other shape, no other design factor.

Cells (fixed here)
- The ten degree graphs with n = 2000 (`make_degree_graphs.py`): random-regular and Erdos-Renyi, d in {5, 10, 20, 40, 80}.
- p = 1/2, gamma 1, tau 1, Bernoulli assignment; sigma in {0, 1}; 500 replications per cell, seed `cell_seed` of the
  cell label (`sat_k<kappa>`, p, gamma, design, sigma), as `run_grid.py`. 180 cells: 10 graphs x 9 kappa x 2 sigma.
- Per replication, the rev. 10 inputs (`study.run_cell_h9`): REG-A's range-1 estimate and HC1 SE; the conditional bias
  E[est | z] - truth from the noise-free mean (`dgp.potential_mean`); the worst-case bias b1 over |f''| <= 1 (the
  bounded class, `honest.worst_bias`, which depends on the assignment and the graph only, not on kappa).

Quantities (computed after the runs, not frozen by them)
- Exact projection bias B(kappa): the mean over replications of the conditional bias, with its Monte Carlo SE. It is the
  design mean of the noise-free estimator minus the truth, and does not depend on sigma.
- SD(kappa, sigma): the SD over replications of est_r1 (sigma 0: the design SD; sigma 1: the total SD).
- Bias-dominated (the H7 rule, with the exact projection bias in place of the measured mean error): |B| >= SD. The
  measured error of the same cells is reported beside it.
- HC1 coverage: share of replications with |est_r1 - truth| <= 1.96 se_r1, with its Wilson half-width.
- Bounded-interval coverage at M_true = M(kappa): est_r1 +/- cv(M_true b1 / se_r1) se_r1, cv the Armstrong-Kolesar value
  (`honest.crit`); its coverage, and the median half-width ratio to 1.96 se_r1. Reported at every kappa, not only the
  kappa where the bias is large.
- Overtaking curvature M_x(d, sigma): along the grid of each graph and sigma, the M at which |B| first reaches SD, by
  linear interpolation in M between the two adjacent grid points where |B| - SD changes sign. If no sign change occurs
  on the grid, it is reported as not reached (above the grid or below it, as the sign shows).

Checks (before the result is read)
- (a) |E[est | z] - truth| <= M_true b1 on every replication, for every kappa > 0 (the bound holds for the true shape; the
  discrete constraints are met by f_kappa at the grid nodes). Violations are reported with their size; a violation
  larger than 1e-6 stops the run as a bug, as in H9.
- (b) kappa = 0: |E[est | z] - truth| < 1e-10 on every replication (REG-A is exact under the linear shape).
- (c) kappa = 4 against the saturating mechanism: its exact projection bias on the same ten graphs (the H9 cells at sigma
  1, `results/h9`, cond_bias averaged over the same replications) agrees with the sweep's within three of the combined
  Monte Carlo SEs. The two use different seeds; the means are the same design mean.
- (d) M(kappa) against the numerical sup |f''| on a 200001-point grid: agreement to a relative 1e-3.

Expectations (stated before the run, not criteria)
- B(kappa) grows with M, close to linearly over the grid (the corner estimate's bias is linear in the shape).
- The bias-dominated share rises with kappa; the HC1 coverage falls with the bias. The H9 interval at M_true holds (coverage
  at least 0.93, as the H9 criterion) where the bias-dominated share is high, and its width is several times HC1's.
- The overtaking curvature M_x rises with d, because the design SD of the linear part grows as the square root of d at
  p = 1/2 while the bias saturates in d (Results, the d sweep). It is higher at sigma 1 than at sigma 0 (the noise adds
  to the SD).
- Criteria: none beyond checks (a) to (d) and the H9 criterion at M_true, which is reported on the same cells. The
  sweep is a reported curve, not a test.

Analysis order
1. Commit this addendum (rev. 13). Then `src/gate_sim/dgp.py` (`saturation_shape`, the `sat_k` names), `honest.py`
   (`shape_curvature` for `sat_k`), `run_grid.py --suite curve` (the cells above, through `study.run_cell_h9`), and
   `scripts/curve_check.py` (the checks, the tables, the overtaking curvature and the long-form CSV).
2. Run `run_grid.py <graph> GRAPHS RESULTS/curve --suite curve` on the ten graphs (one job per graph), then
   `curve_check.py RESULTS/curve RESULTS/h9 RESULTS/curve_cells.csv RESULTS/curve_overtake.csv > RESULTS/curve_check.txt`.
   The outputs go to `results/rev11` in paper-repo, with the README pointer.

Deviation (decided after the first run of rev. 13 had been read; dated 2026-12-02)
- The first run used the nine grid points above. Two results were not resolved by that grid: at sigma 0 the bias already
  exceeds the SD at the smallest positive grid point (kappa 0.5, M 0.617) on 9 of 10 graphs, so the overtaking curvature
  lies below the grid; at sigma 1 it is not reached on the grid at d = 80 (both graphs), and it is bracketed only
  coarsely at d = 5 and 40. The grid is extended by kappa = 0.1 and 0.25 (M 0.105 and 0.280) and kappa = 24 and 32
  (M 178.9 and 292.8). No other part of the design changes. The cells at the nine original kappa values have the same
  labels and seeds, so they reproduce the first run exactly; the check of that is reported. The tests (checks (a) to
  (d)) and the criteria are unchanged. The extension was chosen after the first run had been read, so it is a
  resolution step, not a test: the crossings below the old grid are reported as resolved by the extension, and the
  first run's summary is kept in the record, not reported as a result.

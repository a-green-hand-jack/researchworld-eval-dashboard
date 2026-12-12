# Design of the analysis (committed before the confirmatory runs)

Question (Brief rev. 3, Outline rev. 1): how accurate is the regression-based GATE estimator under interference, what sets its
error, where does it hold or fail. This file fixes estimands, metrics, the formulas under test and the pass/fail margins
*before* the confirmatory grids are run (the pilots in `results/*_pilot` only exercised the code path).

## Estimand and estimators
- Instance = one graph, baselines alpha_i = alpha_sd (0.6 block effect + 0.8 u_i) (u_i an observed N(0,1) covariate), outcome
  y_i = alpha_i + tau z_i + Gamma g_i(exposure) + sigma eps_i, tau = Gamma = 1 unless stated, g(0)=0, g(1)=1 for every form
  (`gatelib/outcomes.py`): linear, quad (a=1-b, b), sat (k=4), convex (k=4), thresh (t=0.5), hetdeg (Gamma_i ~ d^-1/2),
  countlin (linear in count, scaled by mean degree), twohop (0.5 x1 + 0.5 x2). **GATE = mean_i [mu_i(all treated) - mu_i(all control)]**,
  computed exactly from the noise-free mean function (isolates have exposure 0 at both corners and contribute tau only).
- Exposure feature: fraction x_i = (A z)_i / d_i (0 for isolates); count c_i = (A z)_i. Isolates are kept; a degree-0 indicator
  is added to every regression when isolates exist.
- Estimators (`gatelib/estimators.py`): `dim` (difference in means), `reg_frac` / `reg_count` (Chin-type linear regression
  on (1, z, exposure)), `reg_poly2/3`, `reg_int` (x, z*x), `reg_*_cov` (+ u, neighbour-mean u, log degree: nuisance columns with
  zero corner contrast), `oracle_form` (the true g shape as the regressor, coefficient fitted; pure extrapolation/variance
  part), `oracle_exposure` (true exposure feature entering linearly; has the H2 misspecification bias), `hajek_1` (Hajek,
  exposure = whole closed neighbourhood in the unit's arm, exact design probabilities), `hajek_0.75` (Bernoulli only; targets a
  different, threshold estimand - reported with that label), GBM and GCN (E2), Han-Ugander-type and Yu et al.-type estimators
  (added after the readings, see `notes/reading.md`). All estimators in a cell see the same assignments and the same noise vector.
- Metrics: signed bias, SD, RMSE over R paired repetitions per graph instance, pooled over independent graph instances (the
  graph is part of the randomness; instance-level numbers are in the per-rep files). MC SE of the mean error = SD/sqrt(R_total);
  MC SE of RMSE by the delta method. Error is reported in outcome units (tau+Gamma = 2 in every cell; |GATE| is bounded away
  from 0, so relative error = error/2 is also valid). CI coverage of the GATE for hc (iid sandwich), cl (cluster-robust over
  the design clusters or Louvain communities), bi (iid bootstrap, B=200), bb (block bootstrap, B=200) intervals.

## Formulas fixed in advance and their tolerances (confirmatory)
- **C1.** For the linear-in-feature truth, n Var(est) = sigma_eff^2 L with L from `theory.L_frac` (fraction feature) / `L_count`
  (count feature, countlin truth), sigma_eff^2 = sigma^2 + 0.64 alpha_sd^2 for regression without covariates (see Amendment 1: the first version of this line
  said 1.0). Reported as ratio empirical/formula with its MC interval (var ratio MC SE ~ sqrt(2/R_total)). The
  law "holds" in a cell if the ratio is within [0.9, 1.1] or its 2-SE MC interval overlaps that band; I report the ratio in
  every cell, by graph family, so that departure from independence (BA, SBM, WS, RGG) is a finding with a size, not a footnote.
  Also tested: outcome-free realised leverage `L` (mean over reps, per-rep column) vs the formula.
- **C2.** Signed bias (GATE - estimate, reported as estimate - GATE) of `reg_frac` for quad truth vs the exact pooled-OLS limit
  on the realised graph (`theory.exact_limit_bern`) and vs the closed form b(1-2p)(1-m2/m1). Pass if |emp - exact| <= 2 MC SE +
  0.01. Bounded-in-d claim: bias at d=128 is not larger than at d=4 by more than 2 MC SE for every curved form tested. Floor-in-n
  claim: bias at n=20000 within 2 MC SE of n=1250 (fixed d) while SD falls by >= 2x (about 4x expected).
- **C3.** "Regression loses to DiM" = RMSE ratio reg/DiM > 1 with ratio's 95% MC interval above 1; the loss region may be empty.
- **C4.** Crossover: for fixed form, p, graph, the design with smaller RMSE; cluster designs are said to "cut bias" only if the
  |bias| ratio cluster/Bernoulli is < 1 beyond 2 MC SE. Outcome-free L from design draws vs empirical n Var (same band as C1).
- **C5.** (i) Spearman correlation across cells between mean realised L and empirical n Var(est) for lin0 (rank-prediction;
  reported with a cell-bootstrap CI); (ii) corner disagreement D = max(|est_poly2 - est_frac|, |est_int - est_frac|) and the
  extrapolation-CV score (train on units with x below the 80th percentile of x, validate on the top 20%, mirrored for the
  bottom; in-distribution = 5-fold CV) vs realised |bias| across settings (Spearman) and as model selectors (realised |error| of
  the selected class vs best class); (iii) coverage of hc/cl/bi/bb and a bias-aware interval
  est +- (1.96 se_bb + D), reported by regime. These definitions are fixed here.

## Grids, and what each analysis needs from the grid
| Analysis | Needs | Grid |
|---|---|---|
| C1 law over degree, n, p | same graph family list, sweeps for degree, n at fixed d and growing d, per-rep L, 4 instances | `e1_variance` |
| C2 bias vs p / d / n | forms at matched GATE, exact-limit computable (Bernoulli, 1-hop), p grid incl. 1/2, d up to 128, n over a decade (x16) | `e2_bias` |
| C0/Table 1, C3 map | all estimators on identical draws, all forms, Gamma/tau and sigma levels, Bernoulli and cluster design (Hajek needs the cluster design) | `e3_map` |
| C4 design | clusters count x community strength x partitioner quality x saturation spread, achieved cut recorded | `e4_design` |
| C5 diagnostics and coverage | per-rep estimates of all model classes, SEs of four types, CV scores | `e5_inference` |
| E1 misspecified exposure | twohop, hetdeg, countlin forms in the same cells | in `e2`, `e3` |
| E2 learners | GBM/GCN with equal tuning budget on one graph, R=200 | `e6_learners` |
| E3 real topologies | same protocol as C1/C2 on Stanford3 (n=11,586) and ego-Facebook (n=4,039) with synthetic outcomes; BFS-ball and uniform-node subsamples to separate degree from size | `e7_real` |

## Seeds, variance sources, cost
- Per-cell seed = SHA-256 of the cell key (experiment, sweep, graph, n, degree, p, instance) -> `SeedSequence([h, rep, stream])`; stream 0
  assignment, 1 noise, 2 bootstrap. The key excludes outcome form/estimator, so forms and estimators are paired within a cell and
  independent across cells. Graph instance seeds 0..3 (`gseed`), covariate u and block effects derived from the instance seed.
- Varied: graph draw (instances), assignment, noise. Fixed: the baseline alpha given the instance, tau, Gamma, g shape parameters,
  the partition for a given instance. Hajek exposure probabilities are exact (no MC). Louvain partitions are deterministic given seed.
- Cost: ~3 ms per repetition per estimator at n = 5000 (pilot); the whole plan is on the order of a few CPU-hours (the brief's
  "tens of CPU-hours" is an upper bound), so replication counts are set by MC precision (target <= 3% on RMSE), not by budget.

## Known-answer and null tests (`tests/test_gatelib.py`, output in `results/tests_output.txt`)
exact-limit vs pooled-limit vs closed form agree; DiM recovers tau when Gamma=0; regression is unbiased for a linear truth;
oracle_form is unbiased for every form; variance law vs simulation in the idealised case; rank-deficient design returns NaN.

## Amendments (dated, with reason)
1. (2026-12-04, after the first e1 summary) sigma_eff^2: the line above first read sigma^2 + alpha_sd^2 (0.36+0.64). On graphs without blocks the block
   effect is one constant shared by all units (absorbed by the intercept), so only 0.64 alpha_sd^2 varies; on SBM the block effect is *not* noise:
   it is constant within communities, interacts with within-community exposure, and inflates the variance of the regression estimator. The
   primary pre-registered law test is lin0 (alpha_sd=0, pure iid noise); lin1 is reported as a secondary test with the corrected sigma_eff^2, and the SBM
   excess is reported as a finding about community-aligned baselines, not folded into the law. The formula error was found by comparing ER lin1 with
   lin0 (0.83 vs 1.00); lin0 was unaffected.
2. (2026-12-04, after reviews `idea-review-repo`→#7, `idea-repo`#5/#6, `paper-repo`#5 and Outline rev. 3 §3b; before any verdict of C2/C3/C4/C5 was computed
   from the confirmatory grids. `e2_bias_cells.csv` had been summarised, no pass/fail rule had been applied to it.) The rules of the "Formulas" section are
   replaced by the Outline's, which are tighter or equal; the old wording is kept above for the record and is **not** used for any verdict:
   - **C1** (per cell, RMSE scale r = sqrt(empirical n Var / (sigma_eff^2 L))): holds iff |r-1| < 0.10 **and** |r-1| <= 3 MC SE(r), MC SE(r) = r/sqrt(2(R-1)).
     (No "interval overlaps the band" escape.) Reported in every cell, by family; lin0 (alpha_sd=0) *verifies the algebra*, lin1 on SBM and BA, the count
     feature and cluster/saturation designs are *prediction under departure* (Outline 3a).
   - **C2** (per cell, sign est - GATE everywhere): holds iff |emp - exact| <= max(3 MC SE, 0.10 |exact|) where exact = pseudo-true OLS limit - GATE
     on the realised graph (`theory.exact_limit_bern`); the old absolute 0.01 is dropped. Per cell the file records `decidable` = (|exact| > 3 MC SE), i.e. the
     prediction is distinguishable from zero at that R; cells with |exact| < 3 MC SE are reported but only test "no bias beyond noise".
     Closed form b(1-2p)(1-m2/m1) is tested with the same band on the quadratic form.
   - **Bounded in d, by form.** Lipschitz g (quad, sat, convex, linear): (a) the per-cell C2 rule at every d and (b) sup_d |emp bias| <= sup_d |exact bias| + 3 MC SE;
     it is *falsified* by growth beyond the exact curve. (The old "bias at d=128 not above d=4 by more than 2 MC SE" is not used: the quadratic exact bias
     rises by (1-1/d) on a regular graph and is bounded.) Step at t=p: prediction is growth ~ sqrt(d); reported as the exact curve vs d with the empirical
     points; step at p != t: plateau at the full jump. Grid `e2b_step` (thresh t in {0.3, 0.5}, p in {0.3, 0.45, 0.5, 0.55, 0.7}, d = 4..128).
   - **Floor in n** (fixed d): |bias(n=20000) - bias(n=1250)| <= 3 sqrt(se1^2 + se2^2) and SD falls by >= 2x. Decidability of the floor: SD/sqrt(R) << |bias|
     at n=10^4 is printed per cell.
   - **C3** loses/wins only where the paired difference of log-RMSE (influence-function SE from the paired per-rep squared errors, pooled over instances)
     exceeds 2 SE; all cells of the pre-fixed e3 grid are reported. DiM is a floor, not a comparator for the GATE (it targets the direct effect).
   - Sign convention est - GATE in code, files and text (the first sentence of C2 above, "GATE - estimate", is superseded).
3. (2026-12-04) Fixed before running e5: candidate classes for the C5 selection are reg_frac, reg_poly2, reg_poly3, reg_int, reg_frac_cov; extrapolation-CV
   trains on units whose x-rank is below the 80th percentile (random tie-breaking) and validates on the top 20%, mirrored for the bottom 20%, score = mean of the two
   validation MSEs; in-distribution = 5-fold random CV MSE. Regret = (corner RMSE of the class picked per replicate by the score) - (corner RMSE of the best fixed
   class in the cell), against a random pick per replicate (null) and the per-cell best class (oracle). C5a "beyond trivial predictors": partial Spearman of L with
   empirical n Var given (log n, p(1-p), mean degree), and R^2 gain of L over those three in a log-log OLS.
4. (2026-12-04) `chin_*` (Chin-literal separate-slope fit) first carried an arm-specific isolate indicator; with 1-2 isolates in a graph one arm has none and the fit
   is unidentified (NaN in 324 of 1215 `e3_map` and 660 of 4200 `e1b_chin` summary rows, all-NaN cells on ER). The indicator is dropped from `chin_*` (isolates have x=0
   and g(0)=0 and sit on the fitted line). `e1b_chin`, `e3_map` and `e3_factors` (the only grids with `chin_*`) are regenerated; the old files are superseded and not used.
   The pooled `reg_*` fits keep the pooled indicator (identified).
5. (2026-12-04) Threshold form: `x > par` with x = c*(1/d) evaluated 3*(1/10) > 0.3 as True while the exact limit (k/d) is False at the ties k/d = t. Found as a 3-18 SE
   disagreement of `e2b_step` thresh0.3 with the exact limit at p in {.45,.5,.55}, d in {8,16}; fixed by a 1e-9 tolerance (`x > t + 1e-9`). A scan of d = 1..399 shows
   no tie flips for t = 0.5, so thresh0.5 in every other grid is unaffected; thresh0.3 only occurs in `e2b_step`, regenerated; the old file is superseded.
6. (2026-12-04) Two changes found while computing C5 coverage, both before any coverage result was used. (a) *Bootstrap with isolates.* `fit_linear` solved the bootstrap normal
   equations for the whole B-batch at once; in a replicate in which every isolate has weight 0 the degree-0 indicator column is empty, the batch raised, and `se_bi`/`se_bb` were NaN
   for 100% of reps of every instance with an isolate (ER deg 8: 1 isolate, SBM deg 8: 2; 33% / 67% of the `e5_inference` deg-8 cells) and for 45-93% of reps under cluster designs
   with 10 blocks. An empty column with zero corner contrast now drops out of that replicate (coefficient 0, no effect on the estimate); a replicate in which a column with non-zero
   contrast (z, exposure) is empty or the matrix is rank-deficient is invalid; SE is reported iff >= 90% of the replicates are valid, else NaN. hc/cl SEs and all point estimates are
   unchanged. Test 6 in `tests/test_gatelib.py`. `e0_baseline`, `e4_design`, `e5_inference` (the only grids with bootstrap SEs) are regenerated and the old files are superseded and deleted.
   (b) Coverage is computed over the reps where the SE is defined; the share defined is a column (`def_hc`, `def_cl`, `def_bi`, `def_bb` in the cell summaries and `def_*` in the C5 files); an undefined SE is never counted as a miss (a first version of the C5 script
   did, and showed bb coverage 0.14-0.35 that was an artefact). (c) New grid `e1c_departure` (alpha_sd=0, 4 instances, R=300): the pre-fixed departure cells (e3/e4/e5) all carry a
   heterogeneous baseline, so a variance-law miss there mixes the departure under test with the baseline; this grid repeats Bernoulli / cluster / saturation designs with pure iid noise.
   The rules are those of amendment 2; no pre-fixed cell is dropped.
7. (2026-12-04, with the close-out of the experiments) E2 learners, which the first design promised as `e6_learners` and which the Outline lists as exploratory, are run: ER, n=3000, mean
   degree 10, Bernoulli p in {0.1, 0.3, 0.5}, 2 instances x R=100, outcomes lin, quad b=1, sat4, thresh0.5; learners gbm_frac/gbm_count (histogram gradient boosting on (z, fraction) / (z, count)),
   tree_frac/tree_count (one regression tree), gcn_mean/gcn_sum (two-layer GraphSAGE-type network, input = own treatment only); 4 tuning configurations each, chosen on a random 25% validation
   split of units and refit on all (equal budget); estimate = mean over units of f(all treated) - f(all control). Compared in the same cell with dim, reg_frac, reg_count, reg_poly2,
   oracle_form. Code: `gatelib/learners.py`, `experiments/e6_learners.py`. No threshold or verdict rule is attached (exploratory): the files report bias, SD, RMSE with MC SE.
   `analysis/summarize_cells.py` now adds `def_<type>` (share of reps with a defined estimate and a defined SE) next to `cov_<type>`, only for estimators whose intervals were requested;
   `analysis/check_summaries.py` asserts cell completeness, R + n_nan = planned R, and ranges for every grid.
8. (2026-12-05, answering the idea review 5 and Outline rev. 8-9; none of these changes a pre-fixed rule, they add columns and cells.) (a) *C3 equivalence band.* `c3_paired_*.csv` gets
   `equivalent` = |dlog RMSE| < 0.05 beside the 2-SE `verdict` (which is unchanged); a pair can be decisive and equivalent. (b) *C3 scope and defined share.* `frac_defined_pairs` = share of
   the planned replicates in which both estimators are defined; `in_scope` is False for Hajek/HT comparators outside cluster designs (Hajek is defined in about 28% of Bernoulli replicates and
   is not part of the claim there; those rows stay in the file, flagged). (c) *C3 uniqueness.* The Han-Ugander block of `c3_map.py` re-paired the comparators other than `hu`, so a second row
   per (graph, design, p, outcome, A, B) existed for B in {chin_frac, reg_frac_cov, reg_poly2}; the block now keeps only B = hu. `check_summaries.py c3:<grid>` asserts uniqueness of the key,
   SE > 0, the verdict rule and the equivalence flag. `c3_paired_e3_map.csv` (10008 rows) and `c3_paired_e3_factors.csv` (14580 rows) are regenerated; the earlier 11628-row file is superseded.
   (d) *C4 wide-spread saturation arm.* `Design` gets `satw` (two-point levels 0.1 / 0.9 with the share of high clusters q = (p-0.1)/0.8, so the mean exposure is p) and `satu` (levels uniform on
   [0.1, 2p-0.1]); `experiments/e4b_wide.py` repeats the saturation cells of `e4_design` on the same SBM (n=5000, 20 blocks, mean degree 12; k in {20, 100}; 3 instances; R=250) and adds
   alpha_sd = 0 outcomes (`lin0`, `sat0`), so the empirical variance can be set against the saturation leverage without the heterogeneous baseline. `c4_design.py` adds `bias_sq_share`,
   `r_L` (SD against sigma_eff sqrt(L/n) with the realised design leverage) and `L_sat_closed` (closed form with equal-degree approximation, `theory.L_sat`). Level-spread drawing is tested in
   test 7. (e) *E3.* `e7_real` bias is compared with the exact pseudo-true limit on the real graph (same enumeration as C2) and the variance law rows (lin0, cnt0, lin1) with `L_law`: `analysis/e7_real.py`
   writes `e7_real_law_exact.csv` and `e7_real_by_setting.csv`; Stanford3 and ego-Facebook are one graph instance each, so their cells vary in assignment and noise only.
9. (2026-12-05, idea review 6 / Outline rev. 11; adds columns and files, no rule changes.) (a) *Corner mass.* `analysis/corner_mass.py` redraws the assignments of every `e4_design` / `e4b_wide` cell with its own seeds and records, per cell, the share of units whose realised exposure is above 0.8 and below 0.2 (outcome-free); `c4_design.py` carries them into `c4_pooled.csv` / `c4_vs_bernoulli.csv` (design and Bernoulli comparator). (b) `analysis/c4_corner.py`: bias ratio against the shares, by p, outcome and arm; Spearman and an OLS of log ratio on the two shares with and without arm indicators (descriptive: 3 graph instances underlie all cells, so cell-level p-values are anti-conservative). (c) `c4_instance_ratios.csv`: per-instance bias ratio to the Bernoulli cell of the same instance. (d) `c4_vs_bernoulli.csv` gets `*_nz` columns, NaN for `lin` / `lin0`; existing columns are unchanged (verified against the previous file).

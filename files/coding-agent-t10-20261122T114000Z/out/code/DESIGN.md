# DESIGN RECORD (written before the full grids were launched)

Question: with the labelled set (n), unlabelled set (N) and predictor f fixed, can the 95% CI for a mean be made
narrower than PPI / PPI++ while keeping coverage? By how much, and when not?

Target parameter: theta = E[Y] (population mean of the gold label).  Reason: the closed-form theory (efficiency
bound) is exact for the mean, all ppi-python datasets have a mean target, and intervals for the mean are the object
PPI/PPI++ were first benchmarked on.  Regression/quantile targets are NOT studied (stated as a limitation).

## What was already looked at before this record (descriptive, no interval outcomes)
* `results/population.json` (code/population_quantities.py): population R^2 of Y on span(phi(f)) for each basis, i.e.
  rho^2 (linear, = PPI++ oracle) and eta^2_K (basis K).  On the seven raw real tasks max(eta^2_K - rho^2) <= 0.0074
  (forest, in-sample on 1596 points); typically <= 0.003.  On logit-transformed predictions (galaxies, forest, alphafold,
  census_healthcare) eta^2_5 - rho^2 = 0.049, 0.039, 0.089, 0.045.  Synthetic nonlin gamma=1: rho^2=0.254, eta^2=0.75.
* A 40-trial smoke test (5 cells) for timing only; no coverage/width aggregate was read.
* The author therefore EXPECTS (H1) no gain on raw real data.  This expectation is informed by the population
  quantities, which is stated in the paper; the interval experiments were not looked at.

## Setting and protocol (fixed)
* Real-data cells: pool = all records of a ppi-python v0.2.3 dataset; labelled n and unlabelled N=10000 units are drawn
  i.i.d. WITH replacement, independently, from the pool; truth = pool mean of Y.  (So the pool is the population.)
  n in {30,50,100,200,500,1000,2000}.  Variants: raw f, and f_logit = logit(clip(Yhat,1e-3,1-1e-3)) for the four binary
  tasks (galaxies, forest, alphafold, census_healthcare).  This is a constructed "uncalibrated raw score" stress test,
  labelled as such.  Census tasks additionally expose side features X (standardised) to X-methods.
* Plankton: labelled from 2013 pool, unlabelled from 2014 (shift) or from 2013 (noshift); truth = mean of the unlabelled
  year's Y; n in {100,500,2000}.  Ballots: no ground truth for the unlabelled set -> application only (widths), not coverage.
* Synthetic (truth known analytically): nonlin (f=z~N(0,1), Y=z+gamma(z^2-1)+eps, gamma in {0,.25,.5,1,2}, n grid;
  N-sweep N in {1e2,3e2,1e3,1e4,1e5} at gamma=1,n=300), extra (side feature x; (a,b) in {(0,0),(.5,0),(1,0),(0,.7),(.5,.7)},
  n in {100,300,1000}), binpred (calibrated hard labels), covshift (labelled z~N(0,1), unlabelled z~N(mu,1); (mu,gamma) in
  {(.5,0),(.5,1),(1,1)}, n in {100,500,2000}).
* R = 4000 Monte-Carlo trials per cell (coverage Monte-Carlo SE <= 0.35 pp).  Seeds: SeedSequence([20261122, crc32(cell id),
  trial]); a new trial re-draws the labelled sample, the unlabelled sample and the cross-fitting fold assignment.
* All intervals 95% two-sided.

## Methods (all use only Y on L and f (and X) on L u U)
classical_t (labelled only); ppi_z (PPI, lambda=1, ppi_py convention); ppipp_z (PPI++, = ppi_py `ppi_mean_ci`, unit-tested
equal); ppipp_t (same estimator without clipping, variance with n-1-K df, t quantile) = **fair baseline**;
sp3_t, sp5_t, sp8_t (natural cubic spline of f, 3/5/8 df, quantile knots from pooled f, PPI++-type beta, t(n-1-K));
bin10_t (post-stratification into 10 f-deciles; the fixed-sample analogue of stratified PPI); sp3_lam1 (g = OLS fit, lambda=1);
cfiso_t (5-fold cross-fitted isotonic recalibration, then PPI++); select_t (choose among {linear,sp3,sp5,sp8,bin10} by 5-fold CV
residual variance on the labelled data); wilson_ppipp (binary Y only: test-inversion interval with null variance theta0(1-theta0));
X-methods (only if side features exist): linX_t (PPI++ with vector lambda on [f,X]), sp3X_t, cfgbm_t (5-fold cross-fitted
gradient boosting on [f,X]).

## Statistics and decision rules (fixed now)
* coverage with Wilson 95% CI; "valid cell" = coverage >= 0.94; "significant undercoverage" = Wilson upper bound < 0.95.
* width ratio q_m = mean width(m) / mean width(ref); ref = ppipp_t (primary), also ppipp_z; 95% percentile bootstrap CI over the
  R paired trials (2000 resamples).  Clipped widths (binary Y, interval intersected with [0,1]) are reported separately.
* "Valid gain" of m in a cell: upper CI end of q_m < 0.99 AND coverage(m) >= 0.94.
* Theory prediction (population quantities, r=n/N): q_pred(m) = sqrt((1 - R2_m/(1+r)) / (1 - rho2/(1+r))), R2_m = eta^2 of
  basis m from results/population.json (for cfiso/gbm: held-out values).  First-order small-sample cost of K basis columns:
  relative variance inflation about (K-1)(1+r)/n for the true variance; the df-corrected interval absorbs it in the t quantile
  (width factor about t_{n-1-K}/t_{n-2}); coverage loss O(K/n).  These small-n formulas are approximate and are compared, not
  used as decision rules.

| id | hypothesis (falsifiable prediction) | cells | statistic / decision rule | testable? |
|----|-------------------------------------|-------|---------------------------|-----------|
| H1 | On raw real predictions no flexible method gives a valid gain over ppipp_t | 7 raw real settings x n in {500,1000,2000}; methods sp3,sp5,sp8,bin10,cfiso,select | supported if at most 1 of 7 settings at n=2000 has a valid gain by any of these methods; refuted otherwise (list them) | y |
| H2 | Theory: observed q_m matches q_pred where K/n small | nonlin gamma grid, n in {1000,2000}; methods sp5, sp8; N-sweep at n=300 | max abs(q_obs - q_pred) <= 0.02 (n>=1000); <= 0.03 for N-sweep (n=300) | y |
| H3 | Nonlinear miscalibration gives gains growing with n | logit variants (4 tasks), nonlin gamma>=0.5 | valid gain by sp5 or select at n=2000 in all 4 logit settings and all gamma>=0.5; q_pred reported | y |
| H4 | Small n: flexible methods give no valid gain | all raw real settings and nonlin gamma=0, n in {30,50}; sp5,sp8,bin10,select,cfiso | supported if no valid gain in any (setting,n,method) cell with n<=50 | y |
| H5 | Side features help only when informative beyond f | extra (a,b) grid; census (3 tasks) | linX/sp3X/cfgbm valid gain (q<0.99) in extra with (a,b)!=(0,0) at n=1000 where eta2_X - rho2 >= 0.05 (cfgbm only for b>0); none on census at any n | y |
| H6 | Binary/hard predictor: nothing beats ppipp_t | binpred, plankton noshift | max |q_m - 1| <= 0.005 for sp*, bin10 (exact algebraic equivalence = code check); cfiso, select within 0.02 at n>=500 | y |
| H7 | Shift: classical invalid; PPI (lambda=1) valid when residual stationary; lambda-tuned estimators lose validity as n grows | plankton shift n=2000; covshift | plankton shift n=2000: coverage(ppi_z)>=0.94 and coverage(ppipp_t)<0.94; covshift(.5,1): coverage(sp3_lam1)>=0.94 and coverage(ppipp_t)<0.94 | y |
| H8 | Wald small-n undercoverage; Wilson-type fix | binary settings (6 raw binary + 4 logit + binpred), n in {30,50} | wilson_ppipp coverage closer to 0.95 than ppipp_z in a majority of these cells | y |
| H9 | Select_t keeps validity | all cells | report fraction of cells with significant undercoverage vs ppipp_t; no decision rule (descriptive) | y |

Primary comparison: each flexible method vs ppipp_t (fair baseline) and vs ppipp_z (as shipped), chosen before any
interval outcome was aggregated.  Rows marked descriptive carry no verdict.

## Threat check
* Scope of filters: none (no filtering of units).  Support clipping applies to binary Y only and is reported separately.
* Units/scale: basis columns are standardised by the pooled sd of f; X standardised on the pool.  logit uses eps=1e-3.
* Censoring/resolution: not applicable (no run lengths).  Coverage resolution: R=4000.
* Selection confounds: knots/bin edges come from f on L u U (label free); select_t and cross-fitted models use labelled data
  only inside each trial; no tuning on evaluation units across trials; the hyper-parameter choices (df 3/5/8, 10 bins, 5 folds,
  GBM settings) were fixed before the grid and not tuned.  The set of datasets/variants and the logit variant were chosen
  after the population quantities were seen (post-pilot), stated in the paper.
* Replication: random components = labelled draw, unlabelled draw, fold assignment; all re-drawn by a new trial.  The pool
  itself is fixed (inference is about the pool distribution, not about a larger superpopulation).
* Exact identities: binary f makes every basis equivalent to linear (unit test; H6 first clause is a code check).
* Power: R=4000 -> coverage SE 0.34 pp; paired q SE is estimated by bootstrap (smoke test suggests well below 0.01).

## Job plan
Timing (smoke test, 1 trial = all methods): ~0.2 s (no X) and ~0.75 s (with cfgbm).  Grids: `real` (83 cells) then `synth`
(71 cells), R=4000, 36 workers, dynamic queue longest-first via imap_unordered over 50-trial chunks.  Estimated ~2 h each at
perfect scaling.  Order: real first (main text), synth second.  Resume-safe (cells skipped if output exists).

## Addendum A (written while the `real` grid was running, before any interval outcome was aggregated)
Clarifications of ambiguous wording above; no rule was changed after seeing outcomes (RULE_CHANGES log is empty at this point).
* Cell counts: `real` = 11 settings x 7 n + 6 plankton = 83 cells; H8 uses 9 binary settings (4 raw: galaxies, forest, alphafold,
  census_healthcare; 4 logit variants; binpred) x n in {30, 50} = 18 cells (plankton excluded because its n >= 100).
* H5 is evaluated symmetrically from population R^2 (results/population.json): at n=1000, a side-feature method (linX_t, sp3X_t,
  cfgbm_t) must show a valid gain in every `extra` cell where its population R^2 exceeds rho^2 by >= 0.05, and must show no
  valid gain in cells where the excess is < 0.005; on the three census tasks none of the three may show a valid gain at any n.
  (This replaces the shorthand "cfgbm only for b>0".)
* "valid gain" always refers to the upper end of the 95% paired-bootstrap CI of q vs ppipp_t being < 0.99 and coverage >= 0.94.
* Family of tests: H1-H9 are descriptive checks of pre-stated predictions, no multiplicity correction; the number of cells
  behind each verdict is reported.

## Addendum B (compute reality check, before any interval outcome was aggregated; first launch killed after ~9 min with no output saved)
The container has `nproc`=40 but a cgroup CPU quota of 4 cores (/sys/fs/cgroup/cpu.max = 400000 100000); 36 workers were heavily
throttled.  Smoke-test timings were wall-clock under that oversubscription and over-state CPU cost by roughly 2x.  Changes made
for budget reasons only (not outcome-driven): R = 2000 trials per cell instead of 4000 (coverage MC SE <= 0.49 pp), 4 workers,
cross-fitted GBM (`cfgbm_t`) on the census pools only at n in {100, 500, 2000} (all n for the synthetic `extra` cells).  H5's census clause
therefore covers those three n.  All other rules unchanged.

## Addendum C (appendix-only robustness grid, registered while the main grids run; no interval outcome seen yet)
`protocol` grid (run only after the `real` and `synth` grids are finished): the ppi-python tutorial protocol, i.e. n labelled units
drawn WITHOUT replacement from the pool and all remaining units as the unlabelled set, truth = pool mean; settings galaxies
(raw, logit), forest raw, alphafold (raw, logit), gene_expression raw; n in {100, 500, 1000}; R = 1000.  Purpose: check that the
conclusions of the main protocol (i.i.d. with replacement, N = 10^4) are not an artefact of it.  No decision rule beyond: the
sign and rough size of the q ratios and the coverage statements of H1/H3 should agree; disagreements are reported.

## Addendum D (bug found by the first `real` run crashing; no interval outcome had been aggregated)
The first `real` run (15 of 83 cells) crashed in `select_t` on a plankton cell: `bin_features` used `searchsorted(side="right")`, so for a
rare binary predictor all decile edges collapse onto one value and every unit fell in the same bin (silently falling back to the
classical interval in `bin10_t`).  Fixed to `side="left"` (ties go to the lower bin; binary f -> one indicator, equal to PPI++),
`_beta` made robust to all-constant columns, and isotonic direction now set from the sign of the labelled covariance instead of
sklearn's `increasing="auto"` (slow, warns).  All 15 completed cells were discarded and the grid restarted from scratch with
the fixed code (R=2000, 4 workers); `results/population.json` regenerated.  Edge-case test: /tmp-style script now in code/test_edge.py
(binary f -> all basis methods identical to PPI++ on 40 trials x {plankton, binpred} x n in {30,50}).

## Addendum E (POST HOC follow-up, registered after the main grids were analysed; main-grid hypotheses H1-H9 verdicts already printed)
What the main grids showed that motivated it (so the paper must call it post hoc): (i) H2 failed at the registered tolerance for n=1000 and
for the N-sweep at n=300 because the PPI++-type coefficient (pooled-covariance) costs far more than the first-order remark predicts when
the signal is strong: in `nonlin-1`, n=300, N=1e4, sp3_t has q=0.660 against a predicted 0.602 while `sp3_lam1` (OLS coefficient, labelled-sample
covariance) has q=0.606; (ii) on gene_expression (rho^2=0.93) the OLS-coefficient variant sp3_lam1 was 5-15% narrower than ppipp_t at n<=100 with similar
coverage.  Explanation to be tested: PPI++ estimates the coefficient as Cov_L(Y,phi)/((1+r) Sigma_pooled), and the ratio Sigma_L/Sigma_pooled
injects noise proportional to the SIGNAL (beta' Sigma beta), whereas OLS cancels it.  Candidate fix, "LS-PPI": beta_hat = OLS_L(Y~phi)/(1+n/N)
(same population limit beta*, so same asymptotic variance; shrinkage by 1/(1+r) is what distinguishes it from sp3_lam1 for non-negligible r).
Interval: df-corrected t, as for the other `_t` methods.  Methods: ls1_t (f only), ls3_t, ls5_t (spline df 3, 5).
Grid `followup` (119 cells: the 9 real settings gene_expression, galaxies raw/logit, alphafold raw/logit, forest raw, 3 census raw, all `nonlin`
cells incl. the N-sweep, `binpred`, `covshift`), R = 2000, FRESH base seed 20261123 (independent trials from the main grids), methods
classical_t, ppipp_z, ppipp_t, sp3_t, sp3_lam1, ls1_t, ls3_t, ls5_t.  Valid gain keeps its definition (q upper CI < 0.99 vs ppipp_t and coverage >= 0.94); additionally
"no worse coverage" = paired coverage difference vs the reference >= -0.01.
* H10: ls1_t has a valid gain AND no worse coverage vs ppipp_t on gene_expression at n in {30,50,100,200}; and in no raw real setting
  at n=2000 (|q-1| <= 0.01 there).
* H11: ls3_t vs sp3_t and ls5_t vs sp5_t in nonlin-1 and nonlin-2 at n in {300,1000}, N=1e4: ls narrower by >= 3% (paired q interval upper < 0.97) with coverage >= that of the pooled counterpart - 0.01.
* H12: (validity) ls1_t, ls3_t, ls5_t coverage >= 0.94 in >= 90% of the followup cells with n >= 200 (and the same count for ppipp_t reported next to it).
* H13: (large r) nonlin-1, n=300, N=100: q(ls3_t) <= 1.02 vs ppipp_t... prediction q_pred (population) within 0.03.
Mid-run protocol grid (appendix) was started before this addendum and is unaffected (it does not contain the ls methods).

## Addendum F (follow-up results seen; extension of the follow-up grid)
Results of the first follow-up run (119 cells, fresh seed 20261123), already evaluated with the rules of addendum E: H10 supported
(gene_expression, n=30..200: ls1_t q=0.846,0.906,0.954,0.980 with coverage no worse than ppipp_t), H11 refuted (2 of the 3 testable cells;
nonlin-2 has no n=300 cell; at n=1000 the ratio is 0.983, above the 0.97 threshold), H12 supported, H13 supported.  Beyond the registered rules:
ls3_t is narrower than ppipp_t in every cell inspected and its small-n widths in the `nonlin` family are close to the asymptotic prediction,
while the pooled-covariance sp3_t is 18-23% wider than ppipp_t at n=30.
Extension (exploratory, not part of H10-H13): the follow-up grid is re-run on ALL 154 cells of the real+synthetic grids (adds forest-logit,
census_healthcare-logit, plankton, `extra`) with the same seed (so the 119 original cells must reproduce exactly - checked against
results/followup_v1), and with additional side-feature methods lsX_t (OLS-coefficient linear on [f,X]) and ls3X_t, plus sp3X_t/linX_t for pairing.

## Addendum G (after the main text was written; independent review of the draft)
Deviations from addenda A/E found on review and now disclosed in the paper (Appendix B): (i) H11 was registered for LS3-vs-sp3 and LS5-vs-sp5 at n in {300,1000},
gamma in {1,2}; sp5 was not run in the follow-up grid and gamma=2 has no n=300 cell, so only 3 LS3-vs-sp3 comparisons were testable; evaluated with the
paired-bootstrap upper bound of the width ratio (2 of 3 pass -> refuted).  (ii) H12 literal rule (119 registered cells incl. covshift, n>=200): LS3 coverage >= 0.94 in 83% of 71 cells
-> refuted; on iid cells only (deviation) 92% of 85.  (iii) H9 (descriptive) is now reported.  (iv) The wording "pre-registered" was replaced by "recorded in a committed design record".
(v) Scripts evaluate_hypotheses.py / evaluate_followup.py were written after the respective grid had been launched, before outcomes were aggregated.
No result files were changed by these corrections; only evaluation/reporting code and text.

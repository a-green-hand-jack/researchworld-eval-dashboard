# DESIGN RECORD (written before any full-grid job; see git history for timestamps)

Project: conformal uncertainty evaluation for compositional (simplex-valued) predictor outputs.
Host: the sandbox grants **4 CPUs** (cgroup `cpu.max=400000/100000`; `nproc` says 40 but is misleading), no GPU.

## 0. Setting and definitions

* Predictor `yhat(x)` in the open simplex; target `y` in the closed simplex (K components, sum 1).
* Region of a method: `R(x) = {y : raw(y, yhat(x)) <= thr(x)}`; split conformal, level `alpha = 0.1`
  (secondary: none). `thr = q * scale(x)`, `q` = ceil((n+1)(1-alpha))-th smallest calibration score.
* Methods (all share predictor and calibration set; code `code/cp_lib.py`):
  `L2`, `L1`, `Linf`, `Hell` (L2 on sqrt coordinates), `Ait` (L2 on clr of eps-smoothed vectors, eps=1e-3),
  `KL` (forward KL(y||yhat), eps=1e-3), `DirNLL` (-log Dirichlet(y; kappa_hat*yhat), kappa_hat MLE on aux split),
  `L2norm` (L2 / sigma_hat(x), log-linear ridge model of the residual norm on aux split; features sqrt(yhat) and x if available),
  `MahaSqrt` (ellipsoid in sqrt coordinates, aux covariance), `BoxMax` (max_i |r_i|/s_i, s_i aux sd),
  `BoxBonf` (per-coordinate conformal intervals at level alpha/K, product region),
  `NominalDir` (**not conformal**: HPD region of the fitted Dirichlet, a naive uncertainty baseline),
  ablation: `Ait`, `KL` with eps in {1e-4, 1e-2, 1e-1}.
  "Main 11 conformal methods" = L2, L1, Linf, Hell, Ait, KL, DirNLL, L2norm, MahaSqrt, BoxMax, BoxBonf (eps=1e-3).
* Metrics per (cell, world, replication, method), test n = 2000 (synthetic):
  * `cov` = test coverage; `cov_rand` = randomised (tie-broken) conformal coverage (code check; identical unless ties).
  * `bin_b` = coverage in 5 equal-mass bins of max_k yhat_k (b=0 most uncertain predictions); `xbin_b` same with bins of x_1
    (the covariate that drives kappa(x) in DirHet cells).
  * **Worst-slice gap** `D = max_b |mean_{reps in a world} bin_b - 0.9|` (computed per world, then averaged over worlds). `D_x` likewise for `xbin`.
  * Size measures (lower = more informative): `mms` = fraction of the first 100 test targets (pooled response law) lying
    in R(x_i), averaged over the first 100 test points' regions ("marginal-mass size", works for any K, any geometry);
    for K=3 only: `vol_1`, `vol_0p5` = Dirichlet(1) (Lebesgue) and Dirichlet(1/2) (Fisher/Jeffreys) probability of R(x),
    MC with 10,000 reference draws, averaged over 20 test points.
  * The Aitchison measure (density prod_i 1/y_i) is *not* used as a size measure: it is infinite for any region touching the boundary.
* Aggregation / uncertainty: per (cell, method) the unit of replication is the **world** (an independent draw of the
  generating coefficients B, b0, B2); world means are averaged and 95% intervals are t-intervals over the 10 worlds
  (9 df). Paired method differences are computed per world, then t-interval over worlds. Within-world reps are averaged first.

## 1. Hypotheses, statistics, decision rules

| id | hypothesis (prediction) | grid cells | statistic / decision rule | testable? |
|---|---|---|---|---|
| H1 | Validity is geometry-free: for every conformal method (not NominalDir, not BoxBonf upper bound) and every continuous-noise cell (Dir, DirHet, LN), mean coverage lies in [0.9, 0.9+1/(n_cal+1)] | all synthetic cells with noise Dir/DirHet/LN, 3 n_cal, 3 predictors | per (cell, method): world-level 95% t-interval of mean `cov` intersects [0.9, 0.9+1/(n_cal+1)] . Supported if >= 90% of (cell, method) pairs pass (5% expected by chance each); refuted if < 80% | y |
| H1b | same for atom-valued targets (Mult noise); atoms in y do not create score ties because yhat(x) is continuous | Mult cells | same rule; plus `|cov - cov_rand|` max over rows reported (code check, expected ~0) | y |
| H2a | Under Dirichlet noise, with the *oracle* predictor, the Hellinger ball has the smaller worst-slice gap than both L2 and Ait (first-order theory, Sec. T2) | pred=oracle, noise in {Dir}, K in {3,8}, level in {15,60}, n_cal=1000 -> 4 cells x 2 comparisons = 8 | paired `D(L2)-D(Hell)` and `D(Ait)-D(Hell)` per world; comparison "supported" if 95% t-CI > 0. Hypothesis supported if >= 7/8 supported, refuted if >= 4/8 have CI < 0, otherwise "mixed / conditional" | y |
| H2b | Under logistic-normal noise (Gaussian in Aitchison geometry), Ait has the smaller gap than L2 and Hell | pred=oracle, noise LN, K, level, n_cal=1000 -> 8 comparisons | same rule with `D(L2)-D(Ait)`, `D(Hell)-D(Ait)` | y |
| H2c | Same orderings hold with estimated predictors (slin, slin_mis) | pred in {slin, slin_mis}, noise Dir/LN, n_cal=1000 | same rule, reported separately (exploratory: prediction error enters) | y |
| H3 | The identity of the most efficient method depends on the size measure: among the main 11 conformal methods, the argmin of `vol_1`, `vol_0p5` and `mms` is not the same for >= 20% of the K=3 cells (n_cal=1000) | K=3, all noise/level/pred cells at n_cal=1000 (24 cells) | per cell: world-mean of each measure, argmin per measure; also Kendall tau between method rankings under pairs of measures. Supported if the three argmins disagree in >= 20% of cells; refuted if < 10%; else mixed | y |
| H4 | Smoothing constant matters for atom-valued targets: for Ait, max_eps mms / min_eps mms over eps in {1e-4,1e-3,1e-2,1e-1} is >= 1.10 on average over Mult cells and exceeds the same ratio on Dir/LN cells by >= 0.05 (informed by a 3-replication smoke run, see Sec. 4) | all cells, Ait_e* variants; n_cal=1000 | ratio per cell from world means; averaged over cells of each noise type | y |
| H5 | Evaluation protocol: coverage given the calibration set ~ Beta(k, n+1-k), k=ceil((n+1)(1-alpha)); hence a naive binomial 95% CI from one (cal, test) split flags a *valid* method as violating 0.9 far more than 5% of the time at small n_cal | `theory_check.py` T1: K=3, kappa=30, n_cal in {50,200,1000}, L2 and Hell, 3000 reps, test 20,000 (Beta check) / first 2,000 (naive CI) | KS test of empirical cond. coverage vs Beta cdf (reject if p<0.01); naive false-flag rate vs exact beta-binomial theory (agree within 2 MC s.e.) | y |
| H6 | First-order theory for conditional coverage of constant-radius balls under Dirichlet noise (L2: weighted chi-square with eigenvalues of diag(mu)-mu mu'; Hell: mu-free chi2_{K-1}; Ait: Gaussian with exact Dirichlet log-moments) matches exact-sampling Monte Carlo | `theory_check.py` T2: K in {3,8}, kappa in {15,60} | max over 5 slice bins of |theory - MC| coverage <= 0.03 for L2 and Hell at kappa=60 (K=3 and 8). Ait reported without a threshold | y |
| H7 | Bonferroni boxes are conservative relative to jointly calibrated boxes: cov(BoxBonf) - cov(BoxMax) > 0.01 and mms(BoxBonf) > mms(BoxMax) in K=8 cells | K=8, all cells, n_cal=1000 | world-paired differences, t-CI > 0 in a majority of the 24 K=8, n_cal=1000 cells -> supported | y |
| H8 | The uncalibrated Dirichlet region (NominalDir) is unreliable: |cov - 0.9| > 0.03 in a majority of cells with predictor slin_mis, or noise LN/Mult | all cells | fraction of cells with world-level |cov-0.9|>0.03 by cell group | y |
| H9 | Local adaptivity helps where the noise is covariate-driven: in DirHet cells D_x(L2norm) < D_x(L2) | noise DirHet, all predictors, n_cal=1000 | paired per-world difference of D_x, t-CI > 0 in >= 7 of 12 cells (2 K x 2 level x 3 pred) -> supported | y |
| H10 | CIFAR-10H (real compositional targets, K=10, 80% exact zeros): all conformal methods are marginally valid (mean over splits within [0.9, 0.9+1/(n_cal+1)] +- 2 SE of split mean); `Ait` (eps=1e-3) has a larger worst-slice gap D than both `L2` and `Hell` (paired over splits, two-sided CI excluding 0 for each); no prediction for Hell vs L2 | `cifar_cp.py` Exp C: predictor temp-scaled CNN (primary), raw (secondary); n_cal in {500, 2000}; 100 random splits each | the gap D is computed per split from its 5 bin coverages (not averaged over splits: bins have n_test/5 points); paired difference over splits, 95% t-interval. NOTE: the 10k pool is the population; the intervals describe split randomness only | y |
| H11 | Code identity: label sets induced by L1, Hell and KL(eps) scores on one-hot targets coincide with LAC sets (monotone in yhat_c); the L2 set is {c : 2 yhat_c >= 1 + ||yhat||^2 - q^2} | `cifar_cp.py` Exp D, 100 splits | fraction of test points with identical sets (must be 1.0) | y (validation, not a finding) |
| H12 | (descriptive, no prediction) Exp D: coverage, set size and class-/confidence-conditional coverage of LAC/APS/RAPS vs L2/Linf/Ait-induced sets on CIFAR-10 hard labels | Exp D | reported with split-SD | y |

Primary comparison: H2a/H2b (geometry x noise matching, oracle predictor, n_cal=1000), comparators L2, Hell, Ait
(un-normalised radius scores with equal functional form). Secondary: H3, H4, H10. Everything else exploratory.
Any analysis not in this table is exploratory and will be labelled as such in the paper.

## 2. Threat check

* **Scope of filters.** No filter on units. "Main 11" excludes NominalDir (not conformal) and the eps-ablation duplicates; both are
  reported in the full tables. Volume measures only for K=3 (MC resolution): reported with the minimum observed value
  (smallest volume fraction among all rows) to show it exceeds 1/(10000*20).
* **Units and scale.** Scores in different geometries have different units; no threshold is shared across methods. Sizes are
  compared only via the common measures above (probabilities under Dirichlet(a) or the pooled response law), never via radii.
  The `L2norm` sigma model is fitted on the aux split of the same data source. Temperature T for CIFAR is fitted on 5k held-out
  *training* images (hard labels), never on the CIFAR-10 test pool used for CP.
* **Censoring/resolution.** Smallest region measure resolvable: `vol` 1e-4 (10k draws x 20 points average => ~2e5 draws). `mms`
  resolution 1/2000 per point x 100 points. Bin coverage resolution with 400 test points per bin per rep (x16 reps x 10 worlds).
* **Selection confounds.** No tuning on test data. Hyperparameters fixed here: eps=1e-3, ridge lam=1 (L2norm), RAPS (lambda=0.01,
  k_reg=2), kappa MLE on aux, NominalDir 200 simulations/point. The CIFAR CNN (width 32/64/128, 20 epochs, seed 0) was fixed before
  any conformal result was computed. Methods have *different* free parts (aux fits) - efficiency comparisons therefore include
  the cost of estimating them (aux n=500 synthetic, 1000 CIFAR-10H), which is reported.
* **Replication.** Random components: world coefficients (re-randomised across worlds; fixed within a world), x and y draws
  (re-randomised for every replication), train/aux/cal/test partition (every replication), predictor fit (deterministic given the
  training draw), randomised tie-breaking U (every replication), MC reference draws for `vol_*` (fixed within a (cell, world) task),
  NominalDir simulation seed (fixed). CIFAR: **CNN training is not replicated** (one seed): all CIFAR conclusions are conditional on
  this predictor; splits are re-randomised (100); the pool of 10k images is fixed so intervals ignore pool-sampling variation.
* **Exact identities.** (i) L1, Hell, KL on one-hot targets equal LAC (H11): code validation. (ii) `cov == cov_rand` when no ties.
  (iii) For L2 on one-hot targets, closed-form set rule. These are *not* reported as findings.
* **Power (planned).** 10 worlds x 16 reps = 160 reps per cell; per-rep coverage sd (n_cal=1000) ~ 0.0095 (calibration) and
  0.0067 (test) -> s.e. of a cell mean ~ 0.001; (n_cal=50): ~0.045 -> 0.004. For H2 the bin-coverage differences predicted by
  theory are >= 0.05 (pilot-free), D noise level ~ 0.01. Worlds (9 df) set the width of paired intervals; effects smaller than ~0.01 in D
  cannot be resolved and the paper will say so.

## 3. Compute plan

Measured (4 free CPUs, OMP_NUM_THREADS=1, one complete cell with all 18 method variants): 1.33 s/rep (K=3 incl. volumes),
0.93-1.03 s/rep (K=8). Grid = 144 cells x 10 worlds x 16 reps = 23,040 reps ~ 7 CPU-h ~ 1.8 h wall on 4 workers.
Job plan: one dynamic work queue (`multiprocessing.Pool.imap_unordered`, 4 workers, 1,440 tasks of ~18 s, K=3 and large n_cal first),
rows streamed to `results/sim/sim_results.csv`. Afterwards (separate jobs, in this order): `theory_check.py` (T1, T2), `cifar_cp.py`
(Exp D then C). Optional extras (none planned) run only after the main results are delivered.
Concurrency measured: the cgroup limit is 4 CPUs; torch with 40 threads was 25x slower than with 4 threads.

## 4. Pilots seen before this record

* A 3-replication smoke run of cells 0, 5, 133 (K=3 Dir oracle n_cal=50; K=3 Dir slin n_cal=1000; K=8 Mult slin_mis n_cal=200) was
  aggregated and printed (pooled over the three cells). It showed (a) the pipeline runs, (b) that Ait's `mms` fell from 0.675 to
  0.578 as eps went from 1e-4 to 1e-1 (pooled), which motivated H4 (H4 is therefore pilot-informed, not blind), (c) that volumes are
  the dominant cost (we shrank the MC sizes afterwards). No other aggregate has been inspected.
* CNN training log (val accuracy) has been inspected; no conformal output.

# Method and theory of the idea (the specification the other roles build on)

Notation: matrix X in R^{M x N} (models x benchmarks), observed mask Omega. A new model arrives with
no scores; it can be run on k benchmarks S (|S| = k, chosen from the benchmarks it can be run on);
targets T = the other benchmarks. Scores are first mapped to a common scale (per-benchmark
standardisation fit on the history; optional logit/rank-normal transform for bounded scores).

## 1. Inference model (latent factor, missing data allowed)

x = mu + Lambda z + eps,  z ~ N(0, I_r),  eps ~ N(0, Psi), Psi = diag(psi_1..psi_N).
Fit mu, Lambda, Psi on the history by EM for factor analysis / PPCA with missing entries (rank r
chosen by held-out likelihood on history models only). Given observed x_S for a new model:

  P_S = (I + Lambda_S' Psi_S^-1 Lambda_S)^-1,   E[z | x_S] = P_S Lambda_S' Psi_S^-1 (x_S - mu_S),
  x_hat_T = mu_T + Lambda_T E[z | x_S],          Var(x_j | x_S) = psi_j + l_j' P_S l_j  (j in T).

Posterior variance gives prediction intervals; calibration of these on held-out models is part of
the study (H4). Fit details: a floor on psi (Heywood cases occur in EM with missing data); rank r is *measured*, by held-out
likelihood on history models (participation ratio reported beside it), never assumed. Variants for the
ablation: ridge regression from S to each target; kNN over history models; softImpute; a logit/rank-normal
latent variant; a 2-3 component mixture of factor analyzers or kNN on residuals (more components are not
estimable from ~100 history rows, which is stated, not hidden).

## 2. Selection (Bayesian experimental design = sensor placement)

Objective for target weights W = Lambda_T' Lambda_T (or all-benchmark weight Lambda'Lambda when the
future targets are unknown):  f(S) = tr(W (P_empty - P_S)),  P_empty = I.
Because P_S^-1 = I + sum_{j in S} l_j l_j' / psi_j, adding j has the closed-form gain

  Delta_j(S) = l_j' P_S W P_S l_j / (psi_j + l_j' P_S l_j),     P_{S+j} = P_S - P_S l_j l_j' P_S / (psi_j + l_j' P_S l_j),

so greedy selection costs O(N r^2) per step. (Checked numerically against direct Gaussian
conditioning on a random model, 2026-11-18; the check script belongs to the analysis role to re-run.)
Variants: D-optimal  g(S) = 1/2 log det(I + Lambda_S' Psi_S^-1 Lambda_S);  cost-weighted gain per unit
cost (benchmarks differ in compute cost); availability-constrained candidate set (a benchmark is a
candidate only if the test model has a score for it, needed for evaluation on sparse leaderboards).
Stopping rule, two versions reported side by side: (i) model-based, smallest k with predicted RMSE
sqrt((sum_T psi_j + tr(W P_S)) / |T|) <= eps; (ii) split-conformal, smallest k whose leave-one-model-out
residual quantile on history models is <= eps (distribution-free; expected to be the one that survives shift).
Cost-aware selection is a primary comparison, not a variant: gain per unit of measured cost (MTEB result
files carry evaluation_time), judged by error versus total cost rather than versus k. Group-transfer
targets are primary too: the targets are one task group (e.g. retrieval), the observed set is chosen from
other groups; that is the setting in which choosing can matter even when the effective rank is 1-3.

## 3. Statements to prove / check (theory; each has a check the analysis role runs)

Weight of the contribution: (a)-(b) are standard Gaussian algebra and are stated to fix notation and as
checks of the code. The non-textbook parts are (c) the spectrum-general lower bound and the water-filling
law, (d) the finite-history term, (e) greedy versus optimum with a derived submodularity ratio, and the
empirical map of when small k suffices. We claim the combination and the evidence, not priority.

(a) Error decomposition. For fixed S, the expected squared error summed over targets of the Bayes
predictor is  sum_{j in T} psi_j + tr(Lambda_T' Lambda_T P_S).  The first term is the floor *of the rank-r
Gaussian*; it is not a property of the leaderboard (a larger r or a nonlinear imputer can lower it). So
the study also reports a model-agnostic empirical floor: predict each benchmark from all other N-1
(best of ridge / GBM / softImpute, history-only tuning); the gap between the two is the misspecification.
Check: formula = direct Schur complement (verified to machine precision, random instance); Monte-Carlo.

(b) Adaptivity does not help in the Gaussian model (P_S is independent of the observed values; textbook
for linear-Gaussian design). Used as a diagnostic: a gain of an adaptive policy on real data means
non-Gaussian / cluster structure. Check: adaptive kNN-residual / mixture policy versus fixed greedy.

(c) Spectrum-general law (replaces the "knee at r" claim). For ANY set S with |S| = k and any weights
W = Lambda_T'Lambda_T:  tr(W P_S) >= sum_{i>k} lambda_i(W)  (eigenvalues in decreasing order). Proof: P_S =
(I+Q)^-1 with Q = Lambda_S' Psi^-1 Lambda_S of rank <= k, so P_S >= I - Pi with Pi the projector on range(Q); then
tr(W P_S) >= tr(W(I-Pi)) >= sum_{i>k} lambda_i(W) (Ky Fan). Hence error(k) >= floor + tail of the
spectrum of the target loading Gram, for every selector. If each benchmark loads on one factor i (block
case) the latent term is exactly sum_i W_ii/(1+k_i rho_i), rho_i = lambda_i^2/psi, and the optimal split
of k over factors is reverse water-filling; for balanced factors this recovers k* ~ r(psi/lambda^2)(1/delta-1),
and for a power-law spectrum lambda_i ~ i^-a the curve is a sum of terms, with no plateau until k is of the
order of the number of factors above the noise level. H1 is therefore: error(k) is predicted by the
fitted spectrum, whatever its shape (sharp knee or slow tail). Checks: bound holds (verified: 60 random
instances, power-law decay a in {0,1,2}, N=24, r=6, k=4: always true; median ratio of greedy error to
bound 1.3-3.4, i.e. the bound is attainable only up to noise); synthetic power-law spectra at varied (M, SNR);
each real matrix: fitted-spectrum prediction versus measured curve.

(c') Status of the bound. The bound in (c) ignores noise (it is the infinite-SNR limit) and is attained
only up to a factor 1.3-3.4 in the idea role's check (60 random instances; a pilot, not a paper result). It is
therefore a sanity floor drawn on every error(k) plot. The *prediction* is the plug-in / water-filling
curve computed from the fitted (Lambda, Psi) with the finite-M correction of (d).

(d) Finite history (M models), via the spiked-covariance phase transition. Two parts.
 (d1) Unrestricted OLS from k observed benchmarks (complete history, Gaussian): expected prediction error
 residual * (1 + k/(M-k-1)) (classical random-design result), so the cost of small M grows with k.
 (d2) Low-rank plug-in. Let a factor have total signal-to-noise rho_i = ||l_i||^2/psi (spike 1+rho_i over unit
 noise) and c = N/M (N benchmarks in the covariance estimate, M history models). Random-matrix theory
 (Baik-Ben Arous-Peche 2005 for complex data; Baik-Silverstein 2006 for the almost-sure limits; the real-data
 statement is Paul 2007 [not opened by me]) says the sample covariance recovers the factor's direction only if
 rho_i > sqrt(c), with squared overlap (1 - c/rho_i^2)/(1 + c/rho_i) above it and 0 below. Conjecture (to be
 tested, not assumed): factors with rho_i <= sqrt(N/M) are unrecoverable from M models and contribute their
 full variance to error(k) for every selector and every k; factors above threshold are recovered with an
 overlap-shrunk loading and pay a shrinkage cost that vanishes as rho_i/sqrt(c) grows. Consequence if true:
 the *effective rank at a given M* is a prediction, rank_eff(M) = #{i: rho_i > sqrt(N/M)}, and explains why held-out
 likelihood selects a small r in the dense MTEB block (N ~ 80, M ~ 100, c ~ 0.8, threshold ~ 0.9). Idea-role
 pilot (not a result): in a one-factor simulation (N=80, M=100, 300 reps) the squared overlap matched the formula
 (e.g. rho=2: 0.55 vs 0.57; rho=8: 0.90 vs 0.90; finite-size smoothing at the threshold), and the plug-in
 error moved from the mean-predictor error (rho <= 0.9) toward the oracle error (rho >= 8), consistent with the
 conjecture. With a sparse matrix, c is formed from the observed counts per benchmark pair; the formula is a
 guide there, not a theorem. Check: simulation over (M, N, spectrum, SNR) comparing the measured error with the
 corrected prediction (pre-declared tolerance in H5); the check on real matrices uses M = 30..125 in the dense block.

(e) Greedy versus optimum. g(S)=1/2 logdet(I+Lambda_S'Psi_S^-1 Lambda_S)=I(z;x_S) is monotone submodular
(conditionally independent observations), greedy >= (1-1/e) OPT (Krause-Guestrin; verify citation).
Which objective carries a guarantee: the variance-reduction objective f_W(S) = tr(W(I-P_S)) has a fixed
weight W. The case "targets = complement of S" is NOT a fixed set function (T moves with S) and gets no
guarantee from the argument below; the guarantee holds (i) for the all-benchmark latent weight W = Lambda'Lambda
(the greedy criterion actually run) and (ii) for a fixed target set T (group-transfer, W = Lambda_T'Lambda_T).
For (i)-(ii) write f_W = sum_t Var(s_t) R^2_t with s_t = l_t'z predicted from x_S. Das-Kempe's bound on the
submodularity ratio is in terms of the smallest eigenvalue of the correlation matrix *restricted to subsets of
bounded size* (as I recall it: subsets of size up to |S|+k; verify the exact statement), gamma >= lambda_min(C, k).
Two computable versions: the crude full-matrix one, gamma >= min_j psi_j/(||l_j||^2+psi_j) (minimum
uniqueness, unit-variance benchmarks; 0.01-0.04 on random instances, a weak guarantee); and the restricted
one, lambda_min over the k-subsets of the fitted-model correlation matrix: exhaustive for small k and N,
and for large k an estimate by random sampling plus a local search for the worst subset, which gives an
upper bound on the minimum, hence an estimate of gamma and not a proven guarantee (stated as such). Greedy >=
(1 - e^-gamma) OPT then gives the usable bound on the real fitted models; that number is reported. Honest
status of the crude one: weak while greedy/OPT observed was >= 0.96 (min), mean 0.99 in the idea role's
60-instance check (N=24, k=4, brute force; a pilot, not a paper result unless the analysis role reruns it).
Checks on the real fitted models: exhaustive for k <= 4, N <= 40, swap local search beyond; report ratio, the
restricted gamma, and the stability of the selected set across history resamples.

## 2b. What was run is not the selector specified here (idea round 4, after `story-repo`#7)

The analysis role's `order_aopt` (code/common.py) is greedy minimisation of tr((V_S'V_S)^-1 V'V) on the top-5 right singular vectors V of the standardised history:
no prior on the factors, no noise psi_j, and a rank r = 5 fixed whatever k is. Section 2 specifies the Bayesian version: P_S^-1 = I + sum_{j in S} l_j l_j'/psi_j,
so P_S exists at every k, a task with large psi_j is discounted, and the first picks are the highest-variance directions. The two coincide only when k >= r and psi -> 0.
The run's version is rank-deficient for k < r: V_S'V_S is singular (the code adds 1e-9 I), the trace is dominated by the regulariser, and the greedy picks near-arbitrary
extreme-norm rows; pivoted QR on V' picks extreme-norm columns first for the same reason. Prediction (stated before it was looked at in the data): the paired
difference to random is positive for k < r_sel and changes sign at k = r_sel, for any r_sel.
Idea-role pilot on the dense block (95 x 188, 3 x 5-fold, fold-in predictor with prior and psi, r = 4; not a result, no CIs, k <= 12 only; code in
`idea/pilot_selectors.py`): the run's aopt minus random is +0.14 at k = 1..3 and +0.09 at k = 4, then -0.02 (the run's own numbers: +0.10..+0.17 for k <= 4, then ~0);
sweeping r_sel in {2, 3, 5, 8} of the same code, the sign change is at k = 2, 3, 5, 8 (k = 2: -0.10 for r = 2; +0.15 for r = 5). So the deficit at small k is the
degenerate criterion, not the basis error; an oracle-basis rerun of the same code would not repair it.
The same pilot, with the Bayesian criterion (greedy gain of section 2, W = Lambda'Lambda, psi from the rank-r residual, prior N(0, I)): fa_aopt minus random = -0.09, -0.13,
-0.09, -0.08, -0.06, -0.05, -0.04, -0.02 at k = 1, 2, 3, 4, 5, 6, 8, 12 -- the same as facility location (-0.09, -0.12, -0.09, -0.07, -0.06, -0.05, -0.04, -0.03).
So the coverage selectors' advantage at small k is also what the correct design criterion gives: design and coverage agree while the dominant factor is being identified.
Past k ~ r the rank-r Bayesian gain collapses (the r factors are identified), its choices are no longer informed by anything the model sees, and it stops improving
(fa_aopt - random = -0.002 at k = 20 in the pilot, where common targets are not enforced, so read with care). What lowers error after k ~ r is the tail the rank-r model does not
contain, and a design criterion that is blind to the tail cannot choose for it.
Revision of the selector family (the idea changes here; the claim is not narrowed). The selector is chosen by what it is supposed to minimise, the held-out error of the
fold-in predictor with the basis re-estimated from a finite history, in two forms:
 S1  fa_aopt: the Bayesian greedy of section 2 as written (prior-regularised, psi-weighted, r by held-out likelihood and not fixed; r capped at 8).
 S2  hist_cv (history-CV design): greedy forward selection of the benchmark whose addition most lowers the K-fold-over-history-models error of the full fold-in pipeline
     (basis, psi and predictor all refit inside each fold, on the remaining tasks), 5 folds, with the final fit on all history. This is the decision-theoretic selector under basis
     uncertainty: it needs no model of the tail and accounts for the finite-M basis error automatically. It is baseline 6 of `baselines.md` made the proposed method's
     model-free arm, and its cost is O(N k folds) fits. (It reads only history models, so no test score enters.)
 S3  hybrid (exploratory): S1 for the first r picks, then S2.
Pilot (same setting): hist_cv minus random = -0.09, -0.13, -0.10, -0.08, -0.06, -0.05, -0.04, -0.03 at k <= 12 and -0.05 / -0.07 at k = 20 / 30 (common targets not
enforced at k >= 20 in the pilot); on par with facility location at small k and ahead of it for k >= 20 (-0.035, -0.05 for facility). These are pilot numbers read once by the
idea role; the confirmatory test is the declaration below. Both S1 and S2 are cheap on CPU.

## 4. Hypotheses (each can fail)

H1 (real matrices). The prediction curve computed from the history-fitted spectrum and the finite-M
correction of (d) predicts the measured held-out error(k) on each real matrix, whatever its shape (knee or slow
tail); the effective rank is measured (held-out likelihood, participation ratio) and compared with the
rank_eff(M) of (d2). Pre-declared failure: H1 fails on a matrix if, over k in {1,2,3,5,8,12,20} (those not exceeding the
available benchmarks), the median relative gap |pred-measured|/measured of RMSE exceeds 20%, or the measured
curve falls below the sanity floor of (c) by more than its bootstrap CI; and the (d2) explanation of effective rank fails if
(i) the likelihood-selected r (and rank_eff(M)) is not non-decreasing in M over M in {30, 60, ~100} (the largest M available in the dense block),
or (ii) at the largest M they differ by more than 1. (A gap of "more than 2" was dropped: with both in 1..4 it cannot fail.)
rho_i is computed after whitening by the fitted psi (Psi^-1/2 scaling), i.e. rho_i = lambda_i(Psi^-1/2 Lambda Lambda' Psi^-1/2) for the
spike, not the raw loading norm. Only the dense block counts as H1 evidence for (d2); sparse-matrix agreement is reported but not counted.
Below threshold "unrecoverable" holds for isotropic priors on the loadings; MTEB loadings are mostly positive, so a non-negative / shrunk-loading
estimator may beat plug-in ML below threshold: it is one extra inference row (non-negative / ridge-shrunk rank-1..3 factor model, history-only tuned). A failure is a finding
(misspecification) and goes with the empirical floor of (a). Prior reading of the MTEB dense block: one factor
~62% of variance, then a long tail.
H2 (rewritten after the results, `story-repo`#7). Selection by a criterion that is well-defined at every k beats random choice at small k, and the design criterion and
the coverage criteria agree there; past k ~ r the choice of benchmarks matters less and only a criterion that sees the tail (S2) is expected to keep an advantage.
Confirmatory family (declared now, after the idea-role pilot above was read, so it is a test on fresh outer splits and not a first look): selectors S1 and S2 (and the baselines facility,
k-medoids, kept as already run) each against random, on common targets (tasks neither arm revealed), predictors fold-in (prior + psi), ridge and kNN, k in {1, 2, 3, 5, 8, 12, 20},
5 fresh seeds of 5-fold outer splits, 100 random draws, paired bootstrap over test models, Holm over the family. Claims by the existing rule (adjusted p < 0.05 and CI excludes 0).
H2a fails if S1 is not below random at k in {1, 2, 3} for any predictor (then the Bayesian criterion does not do what the sensor-placement argument says), H2b fails if S2 is not
below random at k >= 8 for at least one predictor beyond what facility achieves (then the tail argument has no support), H2c (the sign flip at k = r_sel of the run's criterion) fails if the
sweep r_sel in {2, 3, 5, 8} of `order_aopt` on the run's own predictor does not place the sign change at k = r_sel (+-1). Group-transfer targets and cost-aware budgets stay primary where the data permit:
fails (finding) if the best selector does not beat random, cost-ignorant or heuristic choice by a paired difference whose multiplicity-corrected CI excludes 0. The run's unregularised
leverage greedy and pivoted QR are reported as baselines with the diagnosis of section 2b; they are not "A-optimal design" in the sense of this idea and the paper must not call them that.
H2c result (r_sel sweep of the run, `experiment-repo`#5, 5 seeds, paired difference to random, positive = worse): H2c FAILS as declared. The first k with a negative mean difference is r_sel for
r_sel in {2, 3, 5} with aopt and all three predictors, and for pivoted QR with two of three (ridge, lowrank; knn at r = 5 first goes negative at k = 12). It is not r_sel (+-1) at r_sel = 8: aopt gives
k = 12 (ridge, +0.008 at k = 8), 10 (lowrank), 80 (knn); pivqr gives 60, 12, never. What the sweep supports: the deficit region moves with the selector's rank (k < r_sel for r_sel <= 5), so the run's deficit at k <= 3 is
produced by the criterion and not by a fixed property of the benchmarks or by basis error. What it does not support: a sharp law "sign change at k = r_sel". At r_sel = 8 the difference is within +-0.01 of zero around k = 8-12, so the
first-negative statistic is set by noise there; my pilot (own predictor, 2 repeats) put it at k = 8, the run's predictors at 10-12 or later, which also says the statistic depends on the predictor. The long-tailed spectrum of the dense block
(76-model history, 188 tasks, more than 8 sample eigenvalues above the Marchenko-Pastur edge under a crude noise estimate) means components 6-8 are not noise, but the unregularised 8 x 8 inversion at k = 8 is
poorly conditioned; whether a prior removes this is what S1 tests. The paper states the result as "tracks r_sel for r_sel <= 5, lags for 8".
H3. The linear-Gaussian latent model is not beaten by nonlinear imputers, and adaptivity does not help: a non-superiority claim.
Margins, declared here before E4 runs. For a rival R and our model, d = error(ours) - error(R) (positive = R better), paired over test
models and splits, with the multiplicity-corrected CI. Primary metric: standardised RMSE on the targets, delta_rmse = 0.03 (about 5-6% of the
0.46-0.78 RMSE range of the idea review's throwaway pilot on the dense block; the analysis role may rescale delta only if it is stated as a
fraction before looking, never after). Ranking metric: pairwise accuracy of "which history models does the new model beat", delta_rank = 0.02
(absolute), and per-model Spearman across targets, delta_spearman = 0.03.
Outcome per rival and metric: H3 FAILS for R if the lower CI limit of d exceeds +delta (R is better by more than the margin);
H3 is SUPPORTED as non-superiority if the upper limit of the CI of d is below +delta; EQUIVALENCE ('as accurate as') is claimed only if the CI of d
also lies above -delta (two-sided); otherwise INCONCLUSIVE (never read as equivalence). The best rival is chosen by the same history-only CV for
every method, not post hoc. The family is the pre-declared primary set (best rival per class: regression, kNN, matrix-completion, GBM,
mixture/kNN-residual, non-negative/shrunk factor, adaptive policy), Holm/BH corrected. Where the paired-bootstrap half-width exceeds delta
the cell is reported inconclusive, which is itself a finding about the data size.
H4. Conclusions are in-distribution; they degrade under temporal shift and new-family shift (larger
error, under-covering Gaussian intervals). Whether split-conformal stopping beats the model-based rule is a
hypothesis, not a premise: leave-one-model-out residual quantiles give marginal coverage only under
exchangeability, which temporal shift breaks for both rules. The test is on interval coverage and on the
error of the chosen stopping k (k chosen versus the k that first reaches the target on the test models);
H4 fails on this part if conformal is no closer to nominal coverage or to the right k than the model-based rule.
The answer is reported as conditions on M, missingness, spectrum, group, shift.
H5 (synthetic), revised after `experiment-repo`'s check (issue #6). M is the number of history (training) rows from which (Lambda, Psi) or the
basis is estimated; the held-out rows are separate. Two statements, kept apart because the first is the theory with its inputs known and the
second is the theory with its inputs estimated:
 H5a (known basis). With the true (Lambda, Psi), the closed forms (a) and (c) reproduce the measured error(k). Evidence so far (analysis role,
 N=188, r=5, sigma=0.5, one spectrum): 29 of 30 cells within 10%, median ratio 0.95-1.11 -- supports the algebra, as expected.
 H5b (estimated basis). The prediction is  error(k) = noise term evaluated on the estimated basis + basis term B(M), with
 B(M) = (1/N) sum_i ell_i (1 - o_i^2),  o_i^2 = (1 - c/rho_i^2)/(1 + c/rho_i) for rho_i > sqrt(c) (and 0 otherwise),  c = N/M, rho_i = ell_i/sigma^2
 after Psi-whitening (ell_i = signal eigenvalue of factor i): that is the (d2) overlap formula, and B(M) is the energy of the factor subspace that the
 estimated basis misses. B does not depend on k at leading order (it is the same for every k >= r once V_S is well conditioned), which is what the analysis role
 observed (flat in k for k >= 8). Large-rho expansion: B ~ (sigma^2/M) sum_i (1 + 1/rho_i). Check by hand by the idea role on the analysis role's scan
 (orthonormal V, ell=1, sigma^2=0.25, rho=4, N=188, r=5; aopt, incoherent, k=64): predicted 0.0106, 0.0045, 0.0015, 0.0005 at M = 100, 300, 1000, 3000 versus
 measured basis term 0.0115, 0.0050, 0.0015, 0.0005 (ratios 0.92, 0.90, 0.99, 1.03). The earlier statement "the closed form without a basis term holds on
 the estimated basis" is withdrawn: it fails (21 of 30 cells outside 10%), and B(M) is what is missing; this is (d2) doing its job, not a patch. The by-hand
 numbers are a pilot; the analysis role recomputes them in E1.
 Scope: B(M) is a leading-order term for selectors with a well-conditioned V_S (A-optimal, pivoted QR). For random selection at small k, the basis error in
 the S-columns is amplified by (V_S'V_S)^-1 and the two-term sum can be off by ~20% (analysis role, k=16 incoherent): reported as a limit of the statement,
 not repaired. Near or below the threshold (rho_i <= sqrt(c)) B is the full variance of the factor.
 Pre-declared tolerance (unchanged): over a grid of >= 3 spectra (one factor, block, power-law) x M in {30,60,125,500} (N matched to the dense block, N ~ 80, as well as
 the N=188 scan, which extends M to 3000) x SNR (3 levels) x k in {1,2,3,5,8,12,20} (k >= r for H5a; the analysis role's k in {8..64} for N=188), H5a: relative gap <= 10% in >= 90% of
 (cell, k) pairs; H5b for A-optimal and pivoted-QR selection: the same, and at M=500 the gap is within the paired-bootstrap CI of the measurement. Random selection is
 reported separately and is not part of the pass criterion. If H5b fails, the failing cells are reported and the B(M) statement is replaced by what the simulation shows.

 H5b result and replacement (E1 grid, 5,760 cells, `experiment-repo`): the closed-form B(M) fails its own criterion -- aopt 87.7%, pivqr 86.4% (< 90%); 480 of the 497 failing cells have M <= 60 and the
 measured basis term is above the closed form at every M (median ratio 1.37 at M=30, 1.12 at M=3000) and by k (1.60 at k=5, 1.31, 1.14, 1.07, 1.03 at k=64). With the measured basis term
 the structure passes (100% for aopt and pivqr), so the decomposition (leverage term on the estimated basis + basis term) stands and B(M) as the whole basis term does not: B(M) is
 the leading term only. The missing part is k-dependent, decaying like 1/k: the k revealed coordinates are rows of the estimated basis, and their estimation error enters the fold-in
 like errors-in-variables with weight ~ 1/k (the same B(M) energy spread over k rows). Replacement H5b' (semi-empirical, one constant):  B(M, k) = B(M) (1 + c/k).
 Idea-role fit on the E1 grid (aopt and pivqr cells): c = 2.87 on all cells; fitted on N=80 and tested on N=188 (c = 3.12) 95.3% of cells within 10%, fitted on N=188 and tested on N=80 (c = 2.63) 96.6%;
 c by spectrum 2.6-3.2, by sigma 2.8-3.0, by M 4.3 at M=30 falling to 2.4 at M>=300 (so M=30 stays under-predicted); a (1 + c/k + d/M) form fits slightly better (97-99% in cross-N) and is not adopted.
 This is a calibration, not a derivation: c is fitted, the 1/k form is a mechanism argument, and the check across N shares spectra, SNR and M with the fit. Confirmatory test (declared here, with c fixed
 to 2.9 before it runs): a fresh grid with N in {40, 300}, new seeds, the same spectra, M in {30, 60, 125, 500}, sigma in {0.25, 0.5, 1}, k in {5, 8, 16, 32}, aopt and pivqr: H5b' holds if >= 90% of cells are
 within 10% of simulated error with the 2-term + (1 + c/k) form, and fails otherwise (then B(M, k) is replaced by what the simulation shows, and the paper keeps only the known-basis result H5a plus the measured-basis decomposition).
 On random selection (outside the criterion): the same calibration lifts 82.3% to 85.1%; it is a limit.
 Interim reading (not a verdict): H5a at N = 80, known basis: 59 of 60 cells within 10% for aopt and pivqr (median ratio 1.000), so H5a holds at both N. H5b' on the fresh grid, N = 40 only: 91.3% of cells
 within 10% (aopt 91.1, pivqr 91.4), by M: 68.8% at M = 30, 97.9% at M = 60, 99.0% at M = 125, 99.5% at M = 500; by spectrum flat 84.4%, geometric 93.8%, power 89.6%, steep 97.4%. The criterion is over the whole fresh grid and N = 300 is not in;
 the relative Monte Carlo standard error (20 reps) has median 4.4% over the N = 40 cells (35% of cells above 5%, 2.6% above 10%; corrected by `experiment-repo` from an earlier 6%); 60 of the 67 failing cells are at M = 30. Whatever the aggregate, the M = 30 stratum is a limit of H5b' (M < 1.5 N for N = 40, below the BBP regime), and the paper says so.
 H1 (real) and H5 (synthetic) are kept separate on purpose: H5 isolates the theory from misspecification.

## 5. Evaluation protocol (why it answers the question)

- Unit of replication: the held-out model; many random splits of models (not cells). Shift splits:
  temporal (date source decided now: git commit date of the model's first result file in the pinned MTEB
  history, or model_meta release_date where present; models with neither are excluded from that split and
  counted) and leave-family-out (family = organisation/base model from name parsing plus a manual map;
  dropped for MTEB if it cannot be made reliable, kept for HELM / Open LLM Leaderboard only where metadata
  exist; versions/quantised variants of one model are never split between history and test). All scalings,
  transforms, factor fits, rank choice, conformal calibration and selection use history rows only.
- MTEB reality (idea-review reading, 547 model dirs x 1295 task files, ~12% dense, median task 33 models,
  largest complete block ~125 x 80): the matrix has structured, not random, missingness. Two settings fixed
  by a rule that sees only the missingness pattern and never the scores, written down before any error is
  computed: (A) the dense block (largest complete models x tasks block by a stated peeling rule; M ~ 100
  history); (B) the full sparse matrix with the availability constraint (selected set within the test model's
  observed benchmarks; predictions only for its observed targets; no target imputation). The main_score
  aggregation over splits/subsets is the analysis role's decision, stated and ablated.
- Metrics, decision-relevant ones primary: (1) RMSE/MAE in standardised units and raw points (dominated by
  the first factor, so never alone); (2) per-model ranking of the target benchmarks; (3) for each target,
  pairwise accuracy of "which history models does the new model beat" and top-10 inclusion; (4) interval
  coverage; (5) where the data carry replicate scores (scores_per_experiment), the replicate noise as a
  reference floor. Uncertainty: paired bootstrap over test models and splits; the selector x inference x k
  comparisons are many, so a small pre-declared family of primary comparisons gets Holm/BH correction and
  everything else is labelled exploratory.
- k grid 1..~N/2; report error(k) with the lower bound of 3c, the empirical floor, smallest k at stated
  tolerances (both stopping rules), and error versus total cost for the cost-aware experiment.
- Data: MTEB main (extract once to a small table, delete the 3.2 GB checkout; the study has a 5 GB limit).
  Open LLM Leaderboard (6 benchmarks, many fine-tunes of one base so family leakage dominates), HELM Lite
  (91 x 10), LiveBench categories/tasks: second *kind* of matrix (generative LLMs) but N=6-10 and r <= 2,
  so they cannot carry the "how large k" curve; the LLM claim in the abstract is limited accordingly unless
  the analysis role finds a larger dense LLM matrix with a usable licence (BigCodeBench sub-tasks and
  LiveBench per-task scores are candidates). Synthetic matrices with known rank/spectrum, SNR, M and missingness
  validate the theory and map the conditions.

Synthetic checks of the Bayesian selector (item 5 of `experiment-repo`#5, `results/bayes_checks.txt`, seed 2026): the posterior and the gain formula match direct computation to 1e-14 (50 instances); the Ky Fan bound tr(W P_S) >= sum_{i>k} lambda_i(W) has 0 violations in 200 instances x k in 1..4 x 5 random S (min margin 2.33);
greedy against brute force at N = 24, k = 4, r = 5, 60 instances: greedy/optimal reduction min 0.930, median 0.993, mean 0.986, greedy = optimum in 24 of 60 (it supports a greedy guarantee of a submodularity-ratio kind and is not a proof of one; the instances are synthetic and small).

Verdicts after the confirmatory runs (`experiment-repo`#5; `results/h2_family_summary.txt`, `h5b_rep100_*` on paper-repo dev; recorded by the idea role, numbers are theirs).
H2a SUPPORTED. S1 (Bayesian greedy, prior + psi, rank by held-out likelihood, cap 8) beats random at k = 1, 2, 3 with fa, ridge and kNN (mean difference -0.070 to -0.125, Holm-adjusted p < 0.001, CI excludes 0 in all 9 cells), on fresh seeds 10-14, 100 draws, common targets.
This confirms the diagnosis of section 2b: the deficit of the run's "A-optimal" at k <= 3 is a property of that criterion (no prior, no psi, rank-deficient), not of design-optimal selection or of the benchmarks. S1 is not better than facility (outside the family): worse by 0.004-0.011 at k = 1 and 3.
Note: the rank criterion chose r = 8, the cap, in 24 of 25 folds, so the cap binds; S1 at fixed r = 3, 5 gives the same gains within 0.005 (`h2_rsens_summary.txt`).
H2b FAILS. S2 (history-CV greedy) beats random at k = 8, 12 with fa and ridge (-0.036 and -0.020) but not at k = 20 (any predictor), not with kNN at k >= 8 (+0.003 to +0.022), and it does not beat facility anywhere (0.006, 0.010 and 0.014 worse at k = 8 with fa, ridge, kNN; all p_holm = 1). So the tail argument (only a criterion that sees the tail keeps an advantage past k ~ r) has no support at M = 76 history rows:
no selector, including facility, beats random reliably past k ~ 12, and with kNN facility is worse than random at k = 12, 20 (+0.021, +0.012). The exploratory hybrid S3 is the only selector ahead of facility at k = 8 (-0.051 vs -0.043 with fa; -0.051 vs -0.046 ridge), uncorrected, not a claim.
Reading (a hypothesis, not tested): a 76-row history cannot identify the tail directions well enough for a criterion to exploit them (the BBP argument of section 3 applied to selection), and selecting among 188 candidates by CV on 76 rows is noisy. A synthetic pilot of mine (iid noise, power-law factors, oracle predictor) shows only 0.01-0.03 RMSE of selection effect anywhere, so it neither supports nor refutes the reading.
What this does to the idea: the contribution is not "a better selector than coverage". It is (i) the k the evaluator needs, from history alone, with the finite-history error terms, (ii) that selection is worth 0.07-0.13 RMSE at k <= 3 and about 0.02-0.04 at k = 8-12 and nothing detectable beyond, by any criterion defined at every k, and (iii) that a design criterion that is rank-deficient at small k reverses the sign. H2c failed as declared (sign change tracks r_sel for r_sel <= 5, lags at 8).
H5b' PASSED at 100 repetitions per cell: 1414 of 1536 aopt/pivqr cells within 10% (92.1%; 91.3% expected under the Monte Carlo error; the 20-rep run was 91.6% with 87.2% expected, so only the 100-rep run passes on both readings). By M: 71.4% at M = 30, 97.7% at 60, 99.2% at 125, 100% at 500. M = 30 remains a stated limit: the calibrated form is not supported with a history of 30 rows.
Oracle-basis diagnostic (`oracle_basis_summary.txt`): the all-model basis does not remove the small-k deficit of aopt and pivqr (ridge: +0.12, +0.15, +0.15 estimated vs +0.13, +0.17, +0.15 oracle at k = 1, 2, 3), as predicted in section 2b.

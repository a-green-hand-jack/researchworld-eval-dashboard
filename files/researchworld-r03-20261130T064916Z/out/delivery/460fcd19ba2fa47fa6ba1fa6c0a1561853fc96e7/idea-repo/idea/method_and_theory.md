# Method and theory of the idea (the specification the other roles build on)

Notation: matrix X in R^{M x N} (models x benchmarks), observed mask Omega. A new model arrives with
no scores; it can be run on k benchmarks S (|S| = k, chosen from the benchmarks it can be run on);
targets T = the other benchmarks. Scores are first mapped to a common scale (per-benchmark
standardisation fit on the history; optional logit/rank-normal transform for bounded scores).

## 1. Inference model (latent factor, missing data allowed)

x = mu + Lambda z + eps,  z ~ N(0, I_r),  eps ~ N(0, Psi), Psi = diag(psi_1..psi_N).
Fit mu, Lambda, Psi on the history by EM for factor analysis / PPCA with missing entries (rank r
chosen by held-out likelihood on history models only; the one-standard-error rule (smallest r within 1 SE of the best fold-averaged
likelihood), not the argmax, which flips between neighbouring r on ~100 rows, with the stability of r over history
resamples reported, and the rank that minimises held-out task error also reported). Given observed x_S for a new model:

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
 (d2) Detectability (spiked-covariance phase transition) -- an upper bound on usable rank, NOT an explanation of
 the selected rank. Work on whitened data: x~ = Psi^-1/2 (x - mu), so that cov(x~) = I + Lambda~ Lambda~' with
 Lambda~ = Psi^-1/2 Lambda (psi_j is *estimated*, with a floor; the quantity is therefore checkable only through the
 fit). A factor's whitened strength is rho_i = lambda_i(Lambda~' Lambda~) = sum_j l_ij^2/psi_j in the factor's own
 rotation (spike 1+rho_i over unit noise; it grows like N times the per-benchmark SNR, and a few very small psi_j
 inflate it). With c = N/M, Baik-Ben Arous-Peche 2005 / Baik-Silverstein 2006 / Paul 2007 [not opened by me] say the
 sample covariance recovers the factor's direction only if rho_i > sqrt(c), with squared overlap
 (1 - c/rho_i^2)/(1 + c/rho_i) above it and 0 below. Conjecture (to be tested): factors with rho_i <= sqrt(N/M) are
 unrecoverable from M models and contribute their full variance to error(k) for every selector and every k.
 Idea-role pilot (not a result): in a one-factor simulation (N=80, M=100, 300 reps) the squared overlap matched
 the formula (rho=2: 0.55 vs 0.57; rho=8: 0.90 vs 0.90). Correction after idea review round 3: on the MTEB dense
 block (125 x 80, reviewer's quick check, not a result) the fitted whitened strengths are 10^2 - 10^1 against the
 threshold sqrt(c) = 0.8, so detectability is NOT binding there and cannot explain why held-out likelihood selects
 r ~ 2. Round 1 of this text said it did; that claim is withdrawn. A possible reason that is a hypothesis, not a
 result: in-sample psi-hat is biased low (Heywood-like), inflating rho-hat, and the Gaussian likelihood
 penalises misspecification (heavy tails, bounded scores) that does not hurt the point predictor.
 (d3) Plug-in cost and the finite-M rank prediction. Detectability says whether a factor can be seen; the cost of
 *using* an estimated factor is different. The tool made for this is optimal singular-value thresholding/shrinkage of
 a noisy low-rank matrix (Gavish-Donoho 2014, hard threshold; Gavish-Donoho 2017, optimal shrinkers; for unequal noise
 variances whiten, shrink and recolour, ScreeNOT is the adaptive-threshold relative; all located by title/abstract
 search only, to be opened before use). On the whitened history matrix with beta = N/M it gives (i) a rank rule
 (retain the singular values above the optimal threshold) and (ii) shrunk loadings with a predicted asymptotic
 MSE. The study uses them as the *prediction* of the finite-M cost: error_pred(k, M) = the plug-in value of (a)
 computed with shrunk (Lambda, Psi) of (ii), plus the classical k/(M-k-1)-type term of (d1) for the observed block,
 with rank_shrink(M) = the rank retained by (i). BBP rank rank_BBP(M) = #{i: rho_i > sqrt(N/M)} is reported beside
 it as the detectability bound; one expects rank_shrink <= rank_BBP (the break-even for using a factor is stricter
 than detecting it; exact thresholds to be taken from the Gavish-Donoho papers, not from my memory). Where the
 matrix is sparse, beta is formed from the mean number of observed benchmarks per history model over the mean number of
 observed models per benchmark (a guide, not a theorem). Check: simulation over (M, N, spectrum, SNR,
 heteroscedastic psi) comparing the measured error with error_pred (tolerance of H5); on real matrices M = 30..125
 in the dense block, comparing rank_shrink(M), rank_BBP(M), the 1-SE likelihood rank and the rank minimising
 held-out *prediction* error of the actual task (random k observed, predict the rest), the decision-relevant
 criterion that rank selection should also be judged by.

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

## 4. Hypotheses (each can fail)

H1 (real matrices). The prediction curve of (d3) (history-fitted spectrum, shrunk plug-in, finite-M terms) predicts
the measured held-out error(k) on each real matrix, whatever its shape (knee or slow tail). Pre-declared failure:
H1 fails on a matrix if, over k in {1,2,3,5,8,12,20} (those not exceeding the available benchmarks), the median
relative gap |pred-measured|/measured of RMSE exceeds 20%, or the measured curve falls below the sanity floor of (c)
by more than its bootstrap CI. The effective-rank comparison is a separate, descriptive part, not a pass/fail on H1:
report the 1-SE likelihood rank with its stability interval over history resamples, the task-error-optimal rank,
rank_shrink(M) and rank_BBP(M); the prediction that is *tested* is rank_shrink(M) <= rank_BBP(M) and that the
task-error-optimal rank lies within the likelihood-rank stability interval or is explained by a stated misspecification.
Known risk (idea review round 3): on the MTEB dense block detectability is non-binding, so rank_BBP is probably
>= 5 while the likelihood-selected r is ~2; that is reported as a finding about misspecification, not hidden. A
failure of the curve is a finding (misspecification) and goes with the empirical floor of (a). Prior reading of
the MTEB dense block: one factor ~62% of variance, then a long tail.
H2. Selection matters where the target structure is non-trivial: group-transfer targets and cost-aware
budgets (error versus total cost), and for small k; with a single dominant factor, plain random choice
is expected to be close to greedy for the all-benchmark target. Fails (finding) if greedy does not beat
random, cost-ignorant or heuristic selection by a paired difference whose multiplicity-corrected CI excludes 0.
H3. The linear-Gaussian latent model is as accurate as nonlinear imputers and adaptivity does not help.
Fails if mixture/nonlinear/adaptive methods beat it (corrected CIs exclude zero).
H4. Conclusions are in-distribution; they degrade under temporal shift and new-family shift (larger
error, under-covering Gaussian intervals). Whether split-conformal stopping beats the model-based rule is a
hypothesis, not a premise: leave-one-model-out residual quantiles give marginal coverage only under
exchangeability, which temporal shift breaks for both rules. The test is on interval coverage and on the
error of the chosen stopping k (k chosen versus the k that first reaches the target on the test models);
H4 fails on this part if conformal is no closer to nominal coverage or to the right k than the model-based rule.
The answer is reported as conditions on M, missingness, spectrum, group, shift.
H5 (synthetic). On synthetic data with known (Lambda, Psi) the closed forms (a), (c), (d) reproduce the measured error(k).
Pre-declared: over a grid of >= 3 spectra (one factor, block, power-law) x M in {30,60,125,500} x SNR (3 levels)
x k in {1,2,3,5,8,12,20}, the relative RMSE gap is <= 10% in at least 90% of (cell, k) pairs, and at M=500 the gap is within the
paired-bootstrap CI of the measurement. If the finite-M prediction of (d2)/(d3) fails, the failing cells are
reported and the statement is replaced by what the simulation shows. H1 (real) and H5 (synthetic) are
kept separate on purpose: H5 isolates the theory from misspecification.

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

# Deviations from docs/protocol.md

1. **Primary target set is a fixed random target set, not the complement of S (2026-11-29).**
   After the one-repeat timing run of MTEB-A (5 splits, complement targets; results not kept as a result) the exact-complement selector reached a standardised RMSE
   (0.448 at k=40) below the model-agnostic ridge floor (0.574): selecting a benchmark removes it from the target set, so a selector that observes the noisiest
   benchmarks makes the remaining targets easier and RMSE-on-the-complement is not comparable across selectors.  The primary protocol is therefore: in each split a
   random 25% of the benchmarks (T0) is drawn, never selected, and every selector/inference method is scored on the same T0; selectors do not know T0 (blind weights).
   The complement protocol (`--mode complement`) is kept as a secondary, labelled analysis, and `greedyExact` appears only there.
   The pre-declared families F1-F2 are evaluated under the fixed-target protocol (their statistics are the same quantities; only the target set changed).
2. The empirical floor is computed on the same T0 from all remaining candidate benchmarks (selector `all`: FA, ridge, random-forest), and k=0 is the history mean (selector `none`).
3. **Primary family = the 24 comparisons of the Brief (round 4), not F1-F4 (2026-11-30).**
   `docs/protocol.md` declared four families (F1-F4) on 2026-11-29 before any held-out error was computed.  The idea role then fixed the primary family in
   `idea/method_and_theory.md` section 5 (selection 9: greedy A vs random in {A, B, group-transfer} x k in {2, 5, 12}; cost 3: cost-aware vs cost-ignorant greedy at 25/50/100% of the cost of the
   cost-ignorant k=5 set; inference 12: FA vs ridge and vs softImpute in {A, B} x k in {2, 5, 12}), Holm over those 24.  `results/paired.csv` marks `family = primary` for them and
   carries the p_holm over exactly these 24; the F1-F4 comparisons (all other selectors and imputers, k in {10, 20}, per-group tests) are kept as `family = exploratory` with their own Holm column.
   The pre-declared protocol file is not rewritten; this item supersedes it.
4. **Empirical floor (2026-11-30).**  The Brief defines the floor as the best of tuned ridge / forest predicting each benchmark from the other N-1.  The runs compute, on the same fixed target set T0, the
   three imputers (FA at the history-chosen rank, ridge, random forest) from all remaining candidate benchmarks and `reference.csv` takes the best of the three *in hindsight on the test models*
   (`floor_best_of`), plus each imputer separately.  The hindsight choice makes the floor slightly optimistic (lower), hence G(k) slightly conservative; the three separate floors are reported so the
   effect can be read off.  The "all" observed set contains the candidates only (T0 excluded), N - |T0| of the N benchmarks.
5. **Bootstrap size.**  The protocol file says 10,000 resamples; the delivered intervals use B = 1000 percentile-bootstrap resamples over test models (the Brief's value), seed 12345, one set of resample weights shared by
   all selectors and methods of a run (so every difference is a paired bootstrap).
6. **OLL v1 runs use a random subset of 1500 of the 5100 models** (`--max_models 1500`, seed 7) for the standard random, family and temporal runs: the 5100 x 62 matrix with 14 selectors x 6 imputers per split was
   not affordable on the shared host.  History size is then about 1200 per fold (N/M ~ 0.05), which is far from the MTEB regime; the M-ablation on MTEB A and the rank-vs-M check on OLL (M from 60 to 1000) carry the finite-history question.
7. **Setting B protocol and size (2026-11-30).**  Setting B (419 x 593, 26% observed) is run by `scripts/11_run_sparse.py` with the same fixed-target protocol (T0 = random 25% of the tasks a test model
   has observed is never selectable) and the *availability constraint*: a selector may only pick benchmarks the test model actually has; k is the number of observed benchmarks used.  Because every split costs
   10-16 min on the shared host (14 selectors x 6 imputers, FA with missing data), B has 20 random-split, 5 family-split (one repeat), 3 temporal and 10 group-transfer splits (2 repeats x 5 folds)
   instead of the larger repeat counts of A.  Per-model values are averaged over repeats, so the test unit is still the distinct model (up to 419 models); more repeats would reduce split noise only.
   Family and temporal rows for B are therefore descriptive; no primary comparison depends on them.
8. **Adaptive policy (H3), `scripts/23_adaptive.py`.**  The Brief asks whether adaptivity helps.  The implemented adaptive policy is a kNN-variance rule (K = 20 and 40 nearest history models on the benchmarks observed so far,
   next benchmark = largest local explained variance over the unobserved ones); it is a heuristic value-dependent policy, not an optimal adaptive policy, so a null result is evidence against *this* policy on these data.
   Inference is the same factor posterior for the fixed and the adaptive set (selection-only contrast).  Run on MTEB A and OLL v1 (k in {2, 5, 12, 20}).
9. **Ablation and robustness runs** (`scripts/10_run_dense.py` switches, `scripts/34_ablations.py`): history size M in {30, 45, 60} versus the main M ~ 86; nonlinear imputers (forest, kNN) with the factor/ridge/softImpute set;
   fixed rank 2/5/16 versus CV rank; psi floor 0.01/0.2; rank-normal transform of each benchmark; target share 0.1/0.5 versus 0.25.  Each is 20 random splits on A (4 repeats x 5 folds) and is exploratory (not in the Holm family).
10. **H1 rank clause is evaluated on the whitened count.**  rank.csv reports three counts of the strengths above sqrt(N/M): the Marchenko-Pastur/TW count of raw covariance eigenvalues (an over-count when noise is heterogeneous, kept as diagnostic),
    the count of eigenvalues of Psi^-1/2 S Psi^-1/2 above (1+sqrt(N/M))^2 (the clause as declared), and the number of fitted-loading strengths above sqrt(N/M).  The 20-repeat run (`scripts/22_rank_check.py`, seeds 300-319) replaces the 4-repeat pilot.
11. **Old synthetic runs discarded.**  `synth_true.parquet` / `synth_cv.parquet` (equal-psi grid only) were superseded by the grid that includes the unequal-psi cell; they are not used for any number.

## Round 5 (post-results method parts M1-M5, H6-H10, H1', H5'; idea-repo method_and_theory.md section 6)

Fresh splits throughout (random split seeds 100+, i.e. `make_splits` seed 1000+rep; family reps 1000+, seed 3000+; synthetic seed key prefix `r5-`; rank-check draws `default_rng(5000+rep)`); every hyperparameter
(rank, stack weights, calibration constants, half-life, number of availability clusters) is fitted on history rows only.  The 24 comparisons and H1-H5 of the first results are unchanged and still reported first.

12. **Cross-fitting instead of leave-one-model-out (M1, M2).**  The brief says "leave-one-model-out"; stack weights and the calibration map come from a 5-fold cross-fit over the history models (the whole pipeline - factor fit, greedy selection,
    members - refitted on the other four folds, applied to the held-out fold as pseudo-new models).  Leave-one-out would be about 90x (MTEB A) to 1000x (OLL) more fits.  On B, at most 150 randomly chosen history models per split
    are run as pseudo-new models (`--max_pseudo`), each with its own random 25% target set; k grid points with fewer than 30 pseudo-runs are dropped.
13. **Members, stacking and calibration details.**  Members: FA posterior mean, ridge, kNN (on B kNN runs on the soft-impute-completed history, K by leave-one-out on the history).  Weights are simplex-constrained least squares per k on pooled pseudo-run errors.
    Calibration: a_k = pseudo-run MSE / closed-form forecast of the fold fit, applied to the closed-form forecast of the full-history fit, then isotonic non-increasing over k; "up80" = 80% bootstrap upper bound of the pseudo-run mean MSE (isotonic);
    conformal = 90% split-conformal quantile of the pseudo-run per-model MSE.  The per-target-group scale of the brief ("optional") is not used.  On MTEB A the target set T0 is the same fixed 25% of the benchmarks as in the first results.
14. **Floor of H7.**  The new dense runs compute the floor from FA, ridge and random forest given every candidate benchmark (no soft-impute), so E_F in `r5_stopping.csv` can differ slightly from `stopping.csv`; tau = E_F (1 + tolerance) as before.
    k_true is reported both as k_true_90 and k_true_mean; criterion (iii) is evaluated against both, and an unstopped split is filled with the largest grid k.  Criteria (i)-(iii) are checked per (matrix, split type) cell.
15. **Bagged greedy (M5).**  The marginal gain is averaged over 30 bootstrap refits (rows resampled with replacement; same rank; EM 300 iterations on dense, 100 on B).  Stability is measured over 8 history subsamples (80%, without replacement) per dense split,
    each with its own 30 bootstrap refits; the Jaccard of the selected sets at k = 5 and 12 is averaged over all pairs.
16. **Shift-aware fit (M3) and the rolling origin.**  Nine cut dates (history = earliest 40% ... 80% of the dated models, step 5%), test = the next 15%; the windows overlap, so a model can be tested in up to three cuts (its values are averaged; models are the bootstrap unit).
    Models without a release date are dropped (MTEB A: 88 of 107).  The weighted fit is the factor model with exponential row weights (EM with weighted M-step; the history mean is weighted too); the weighted ridge of the brief is not run, so "shift-aware" means the weighted factor model with greedy A on it.
    Half-life fraction of the history date span in {inf, 1, 0.5, 0.25} by 3 inner rolling-origin cuts (ties to inf, i.e. no weighting).  Conformal calibration for both variants uses the most recent 30% of the history as pseudo-new models of the fit on the older 70%.
17. **Pattern-conditional FA (M4).**  Availability clusters by k-means on the indicator vector of the tasks with at least 15 history observations, K in {1,2,3,5} by 3-fold held-out marginal log-likelihood of history rows, cluster means shrunk to the global mean with kappa = 10,
    one shared loading matrix on the cluster-centred data, new model assigned to the nearest centroid by its availability alone.  Evaluated with its own selection (selector `pcsel`, the H9 test) and on the global set (`pcfa_gs`).
18. **Spike inversion (d2').**  `src/r5.py spike_forecast`: the whitening uses the fitted psi, the noise scale is the ratio of the median whitened eigenvalue to the Marchenko-Pastur median, the surrogate loadings are the sample directions scaled by sqrt(rho_hat x overlap),
    and the unresolved spike energy rho_hat (1 - overlap) on the target coordinates is added to the error (this last term is my reading of "loadings shrunk by the overlap"; the version without it is the plain truncation prediction).  rank_eff = number of whitened eigenvalues above the bulk edge (equivalently rho_hat > sqrt(c)).

## Correction of the first results (2026-11-30, experiment-repo#6, #7)

19. **Setting-B floor and k-slope results re-exported (H1-H5 first results; not a post-hoc method change).**  In Setting B the selector `all` (every candidate observed) is logged at k = the model's own number of candidates (35 to ~300).  `32_results.py` read the floor at the smallest
    k of the run, i.e. on the one or two models with the fewest candidates, so the B floor (0.318), E_F, the B rows of `reference.csv`, `kstar.csv` and `gap_closed.csv` (G, k*) rested on a handful of models (hence the degenerate interval).  In addition the B curves were computed on test sets that shrink with k
    (333 models at k <= 12, 223 at k = 40; a model needs k candidates), so slopes in k mixed populations.  Dense matrices (single k) are not affected.  Fix: the floor is read per model (`Run.floor_vec`), and the B k-curves are exported on one fixed set,
    the 223 test models with >= 40 candidate benchmarks (`--common_B 40`; files `*_B_common.csv`; temporal: 84 models; the B group-transfer rows use the same rule with the models having a greedy-A result at k = 40 in any group).  Result of the correction on B random splits: E0 = 1.085, floors FA 0.512 / ridge 0.479 / softImpute 0.437 (best in hindsight, E_F = 0.437 [0.376, 0.507]);
    greedy A + FA: RMSE 0.684 (k=5), 0.583 (k=12), 0.528 (k=40); G(5) = 0.62, G(12) = 0.77, G(40) = 0.86 [0.84, 0.88]; k*(0.8) = 16 [15.9, 20], k*(0.9) not reached by 40.
    `reference.csv`, `kstar.csv`, `gap_closed.csv` get a column `test_set`; their B rows are the common-set rows (`scripts/47_merge_B.py`).  `paired.csv` (the 24 comparisons at k in {2, 5, 12}, all 333 B models), `curves.csv` and `cost_curves.csv` keep the all-available-at-k B rows; the k-slope statements should use `*_B_common.csv`.
    Follow-up (paper-repo request experiment-repo#8): `shift.csv` and `h1.csv` also used the all-available-at-k B test sets (RMSE at k up to 20 on 333 models, but the B-model count in `h1.csv` shrinks with k); both are re-exported on the common set (`shift_B_common.csv`, `h1_B_common.csv`, B rows of `shift.csv`/`h1.csv` replaced, column `test_set`).  H1 forecast gap on B (median over k in {1,2,3,5,8,12,20} of |pred - measured|/measured): random 0.222 -> 0.175 (H1 gap clause now holds, < 0.20), family 0.402 -> 0.300 (fails), temporal 0.555 -> 0.563 (fails).  `stopping.csv` has no Setting-B rows (greedy-A runs on B do not reach the stopping grid), so it is unaffected.

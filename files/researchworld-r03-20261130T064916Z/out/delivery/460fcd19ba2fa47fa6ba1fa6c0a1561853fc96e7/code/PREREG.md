# Pre-declared analysis plan (written before any E1 error was computed)

Written 2026-11-30, before the main runs. The pilot that preceded it: one split of the MTEB dense block (seed 0, 6 selectors x 6
methods) used only to debug code and time the runs; its numbers are not reported. Deviations from this plan are listed in
`DEVIATIONS.md` with their reason.

## Data and blocks (rules use names, split names, subset counts, language tags and the observed mask only, never the scores)
- MTEB results at commit 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383. Cell = `main_score` averaged over the hf_subsets of the task's canonical
  split (split with most models, ties test>validation>dev); tasks whose subset count differs from the task's modal count are missing for that
  model; `*SpeedTask` excluded; one revision per model dir (the one with most tasks). `src/mteb_matrix.py`.
- Block A (all languages): greedy peel of the observed mask (drop the row/column with the lowest observed fraction, ties: column) until complete.
  Block E (English-only tasks, language tag eng-Latn): same rule on the English tasks. Setting B (sparse full matrix) is defined in `experiments/`
  before it is run.
## Protocol
- Unit = held-out model. Split: 20% of the models held out at random (no family constraint in E1), history = the rest; 160 splits for A.
  Everything (standardisation, transforms, factor fit and rank, selectors, tuning of every method) uses history rows only.
  Observed set S is the same for all test models of a split (fixed, non-adaptive); targets = all other benchmarks.
- k grid: 1,2,3,4,5,6,8,10,12,16,20,30,40,60,80 (<= N/2).
- Primary metric: RMSE in history-standardised units (also raw points x100). Secondary: pairwise accuracy against history models,
  within-model profile correlation, MAE, interval coverage.
## Uncertainty
- Test-model errors are averaged over the splits in which the model was held out, giving one number per model; paired comparisons are
  differences of these per-model numbers; the CI is a percentile bootstrap over models (10,000 resamples). The random selector is
  averaged over 30 (cheap methods) / 2 (trees, soft-impute) draws within each split.
## Primary family (Holm-corrected, family-wise 0.05): paired difference in MSE (selector minus random), inference = FA posterior,
  k in {3,10,20}, selectors in {aopt, aopt_comp, greedy_ridge, kmedoids, pivqr} = 15 comparisons; and inference comparison at random S:
  FA minus {ridge, trees, knn} at the same k = 9 comparisons. Everything else is exploratory and labelled so.
## Hypotheses and their failure rules: as in `idea/method_and_theory.md` section 4 of idea-repo (H1-H5). H2 fails if no selector beats random in the primary
  family after Holm correction; H3 fails if trees/knn/mixture beat FA with corrected CI excluding 0 at the primary k.

## Amendment 1 (2026-11-30; written after the E1/E5/E7 jobs were launched and before any E2/E3/E4/E8 error was read)
Experiment names below are this repo's (EX); `story-repo`'s Outline numbers them differently (story E1 = our E7 synthetic, story E2 = our E1/E2,
story E3 = our E3, story E4 = our E8, story E5 = our E4, story E6 = our E5/E7 ablations, story E7 = our theory checks, story E8 = our E6).
- **E2 setting B** (`src/blocks.get_sparse`, `experiments/e2_run.py`): tasks observed for >= 40 models and models with >= 30 such tasks, iterated to a
  fixed point (mask only). 80/20 random model split, history rows keep their NaNs (FA by EM; ridge/kNN use a history-only FA-conditional-mean fill).
  A test model can only be asked for benchmarks it has a score for: candidates = its observed set O_m, targets = O_m minus S; k <= |O_m|/2.
  Selectors: random(20 draws), covered, aopt_comp, aopt_avail (group objective with targets=O_m), greedy_ridge, kmedoids. Trees/softImpute are not run in B
  (per-model refits too slow); stated as a scope limit. Not part of a corrected primary family; paired CIs, exploratory.
- **E3 group-transfer** (`e3_run.py group A`): groups = task `type` (task_types.csv) with >= 9 tasks in block A: Retrieval, Classification, Clustering, STS,
  PairClassification. Candidates = tasks outside the group, targets = the group. Primary family (Holm): paired MSE difference to random, FA inference,
  k = 5, selectors {aopt_group, greedy_ridge, kmedoids} x groups {Retrieval, Classification, Clustering, STS} = 12; plus aopt_group minus aopt (group-blind) at
  k = 5 for the same 4 groups = 4. Other k, groups, methods exploratory. Control (all-benchmark target) = E1.
- **E3 cost** (`e3_run.py cost A|E`): cost of a task = median `evaluation_time` over all models having it, clipped to [1, 1e5] s (missing -> median of medians;
  many tasks sit at the clip, a limitation). Cost-aware = gain per cost. Error is read at equal total cost: for every held-out model the error-vs-log(cost)
  curve of a selector is linearly interpolated at the budgets {10, 30, 100} s. Primary family (Holm, 6): aopt_comp_cost minus random and aopt_comp_cost minus
  aopt_comp, FA inference, at the three budgets. The cheapest-first selector is a descriptive baseline.
- **E4 shift** (`e4_run.py`): date = first commit of the model's results in the MTEB results repository (every model has one; `model_meta.release_date` is
  present for 13% of block-A models and not used). Temporal: three cutoffs, history = first 50/65/80% of models by date, test = the next 20% of all models,
  later models are excluded. Family: leave-one-organisation-out (organisation = model_dir prefix) for the 15 organisations with >= 3 models in block A.
  Reported: error per held-out model against the same model's E1 error in random splits (paired by model, bootstrap over models), FA interval coverage.
  Descriptive, not a corrected family.
- **E8 stopping rules** (`e8_run.py`): tolerance tau on RMSE in history-standardised units, k from the grid. Model-based rule: smallest k whose predicted RMSE
  sqrt(mean posterior variance of the targets) <= tau. Split-conformal rule: smallest k whose 90% quantile ... (see the file's docstring, fixed before it runs);
  both use history rows only. Scored on held-out models: share of models whose realised RMSE at the chosen k is <= tau (target >= 0.9 for the conformal rule) and
  the chosen k against the smallest k at which the held-out models' mean RMSE reaches tau. Descriptive.
- **E6 LLM leaderboards** (`e6_run.py`): same protocol on Open LLM Leaderboard (N = 6), HELM Lite, LiveBench with the split unit = model; family-leakage guard by
  holding out whole base-model families where a family field exists; K grid up to N/2. Descriptive.

## Amendment 2 (2026-11-30; written after reading the plug-in curve of E8 (median relative RMSE gap -12% on block A, i.e. optimistic), the E5 transform/MFA tables and the E5b rank sweep, and before `e9_h1.py` produced any number)
Honest status: Amendment 2 fixes the H1 operationalisation *after* seeing that the unshrunk plug-in curve is optimistic; the shrinkage and the (d1) factor are the idea role's
pre-existing prediction (Brief rev 5, (d3)), not tuned to the result, but the choices below were not fixed before E8 was seen.
- **H1 prediction curve** (`e9_h1.py`; blocks A and E; history subsampled to M_h in {30, 45, 60, all}; 100 splits with the E1 seeds; k in {1,2,3,5,8,12,20}).
  Fitted model = FA at the argmax-likelihood rank (cap 10) on history. Whitened history matrix X~ = (X - mu) / sqrt(psi-hat); Gavish-Donoho (2017) Frobenius-optimal
  singular-value shrinkage with sigma = 1 and beta = min(M,N)/max(M,N); loadings recoloured with sqrt(psi-hat); the model thus obtained is the "shrunk FA" (fa_shr, also
  evaluated as a predictor). Prediction = mean over the targets of the shrunk-model posterior variance, times (1 + k_e/(M - k_e - 1)), k_e = min(k, r_shrink)
  (the d1 factor). **Primary pass/fail**: median over k of |pred - measured| / measured of RMSE <= 20% where measured = RMSE of fa_shr on the held-out models, selector
  aopt_comp and random reported separately; the floor test: measured RMSE minus the Ky Fan floor (target set T = complement of S, fitted W) has its bootstrap CI above 0
  at every k. Secondary (reported, not pass/fail): the same prediction against the measured error of the argmax FA; the plain plug-in (E8) and shrunk without d1.
- **Rank comparison** (descriptive): argmax rank, 1-SE rank (smallest rank whose held-out log-likelihood is within one SE of the paired difference to the best), their spread over
  the 100 history resamples (= splits), rank_BBP = #{whitened rho_i > sqrt(N/M)} computed from a rank-16 fit (so it is capped at 16), rank_shrink = #{singular values above the
  Gavish-Donoho (2014) hard threshold for known sigma = 1}, rank_shrink with the unknown-sigma (median) rule, and the task-error-optimal fixed rank for random sets at k in {3,8,20}.
  Tested prediction: rank_shrink <= rank_BBP (fraction of splits); task-optimal rank inside the 10-90% range of the 1-SE rank, else reported as misspecification.

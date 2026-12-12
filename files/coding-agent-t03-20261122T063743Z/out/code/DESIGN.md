# DESIGN RECORD (written before the full grid is launched)

Task: how reliable is a *single run* of a stochastic SHAP estimator as the basis for a tabular model's per-prediction
feature attribution, at realistic compute budgets. Everything below is fixed before any full-grid job starts.
Pilots already seen: (i) code identity checks, (ii) German/xgb, 8 instances x R=8 (timing + rough variance); these
numbers informed the grid size and the ov10 metric, not the thresholds.

## 0. Setup (all fixed)
* Datasets (d = number of model input features = number of explained features):
  pima (8), gmsc (10; 40k-row random subsample), acs_income (10; CA-2018, 40k subsample), acs_employment (16; same),
  german (61, nominal attributes one-hot), arrhythmia (262; constant columns dropped; class = any arrhythmia).
  70/30 stratified split, seed 0 in the main grid.
* Models (fixed hyper-parameters, no tuning): lr (standardise + L2 C=1), rf (100 trees, min_samples_leaf=5),
  xgb (150 trees, depth 4, lr .1, subsample .8, colsample .8), mlp (64-64, early stopping).
* Explained quantity: predicted probability of class 1, for all models. Value function: interventional (marginal)
  expectation over a background of 50 training rows drawn once per cell. Explained "features" = model input columns.
* Instances: N=60 random test rows per cell (arrhythmia: N=40, test set only 136), the same rows for all explainers.
* Explainers (shap 0.51.0): `ke_noreg` = KernelExplainer, l1_reg=False (plain sampled Shapley-kernel regression);
  `ke_def` = KernelExplainer with the library default l1_reg="num_features(10)", run only at the default budget;
  `pe` = PermutationExplainer (antithetic permutations).
* Budget: native parameter n (KernelExplainer `nsamples` / PermutationExplainer `max_evals`), grid
  n = n0 * {1/16, 1/4, 1, 4}, n0 = 2d + 2048 (the library's 'auto'), keeping n >= 2d+1. `pe` at 4*n0 is only run for
  d > 16 (compute). Realised cost = number of coalition evaluations (model rows / 50) is logged per run; since PE's
  delta-masking evaluates fewer rows than n, cross-explainer comparisons are made on realised cost where stated.
  The grid is capped at 4*n0: "budget needed" is censored at the cap and is reported as "not reached", not extrapolated.
* R = 12 independent runs (different seeds) per (instance, explainer, budget). Model, background and instance are fixed.
* Reference attribution phi*: exact enumeration (d<=10 all models; d=16 lr/xgb/mlp), exact interventional TreeSHAP
  (rf, d>=16), and for lr/xgb/mlp at d=61, 262 a single high-budget PermutationExplainer run with n=64*n0
  ("pe64", approximate). The pe64 approach is validated on rf at d=61,262 (20 instances each) against exact TreeSHAP.
  Statistics that use an approximate reference are flagged; the primary statistic does not use any reference.
* Metrics (ranking by |phi|, ties by index): ov_k = |top_k(u) ∩ top_k(v)|/k, k in {1,3,5,10 (only if d>=12)};
  eq3 = top-3 sets identical; rbo = extrapolated RBO (p=.9, depth min(10,d)); rel_l2 = ||u−v||/||v||;
  sign3 = share of reference top-3 features whose sign agrees.
* Uncertainty: instance is the unit of replication. Per-instance score = mean over all 66 run pairs (pairwise
  metrics) or over 12 runs (vs-reference metrics). Cell mean with 95% percentile bootstrap CI over instances
  (5000 resamples, seed 0). Pooled statistics use a stratified (by cell) instance bootstrap.

## 1. Hypotheses and decision rules
Primary statistic **S1(cell, explainer, n)** = mean over instances of pairwise ov3 between two independent runs.
Verdict per cell: *reliable* if lower CI bound >= 0.90; *unreliable* if upper CI bound < 0.90; else *inconclusive*.
(tau=0.90 means two runs disagree on <=0.3 of the 3 reasons on average; sensitivity tau in {0.8, 0.95} is reported.)
Companion instance-level statistic: share of instances with mean pairwise eq3 >= 0.9 ("instance-reliable share").

| id | hypothesis / prediction | grid cells | statistic and rule | testable? |
|----|-------------------------|-----------|--------------------|-----------|
| H1 | "A single default-budget run is reliable everywhere": verdict *reliable* for ke_def and ke_noreg and pe at n0 in all 24 cells. Prediction: false; failures concentrate at large d and for ke_def. | 24 cells x {ke_def, ke_noreg, pe} at n0 | S1 verdict per cell; H1 rejected if any cell is not *reliable* | y |
| H2 | Reliability rises with budget; give the smallest grid budget with verdict *reliable* (n*). | 24 cells x {ke_noreg, pe} x budget grid | S1 vs realised cost; n* or "not reached"; count of non-monotone steps whose drop exceeds both CI half-widths | y (censored at 4 n0) |
| H3 | The library-default feature selection (num_features(10)) hurts at d>10: lower S1 and lower agreement with the reference at k=5 than ke_noreg at the same n0. | d in {16,61,262} x 4 models, ke_def vs ke_noreg at n0 | paired per-instance difference (ke_def−ke_noreg) of pairwise ov3 and of ov5-vs-reference, stratified bootstrap CI; supported if CI excludes 0 in the predicted direction | y (vs-reference part uses approximate reference for lr/xgb/mlp at d>16) |
| H4 | Neither ke_noreg nor pe dominates: sign of paired difference in S1 at equal realised cost varies across cells. | 24 cells, cost-matched by interpolating S1 on log realised cost (descriptive) and equal native n | paired difference with CI per cell; number of cells favouring each | y (descriptive) |
| H5 | Explainer-run noise at n0 is smaller than the variation that comes from redrawing the 50-row background or retraining the model with another seed (trees). | rf, xgb x 6 datasets; stage `noise`: 6 background redraws, 6 retrain seeds (same split), TreeSHAP | pairwise ov3 for the three sources, cell means + CI; supported in a cell if explainer-noise ov3 CI lies above both others | y |
| H6 | A cheap self-check works: the agreement between two independent half-budget runs predicts whether the averaged estimate has the same top-3 set as the reference. | all cells with a reference, ke_noreg and pe at each budget (pairs of runs r,r+1, r even) | AUROC (label: combined top-3 set = reference top-3 set; score: ov3 of the two halves) pooled over cells where both labels occur, cluster-bootstrap CI; useful if CI lower bound > 0.6; compared with AUROC of the single-run margin (|phi|_(3) − |phi|_(4))/|phi|_(3) of the combined estimate | y |
| H7 | Cell verdicts do not depend on the particular trained model/background/instances. | stage `rep`: seeds 1,2 (new split, model, background, instances), N=30, R=12, ke_noreg, ke_def, pe at n0, all 24 cells | verdict of S1 in seeds 0,1,2; report share of cells with identical verdict; range of S1 | y |
| Q2 | Accuracy companion to H1: agreement of a single run with phi*: mean ov3 vs ref, median rel_l2, sign3 | cells with reference | same verdict rule applied to ov3-vs-ref, flagged where reference approximate | y |

## 2. Threat check
* *Filters.* None on instances (random draw). Dropped columns: constant columns of arrhythmia only. Top-3 cut: the claim
  is about the top-3; k=1,5,10 and RBO are reported so the cut does not hide a change. The pilot shows ov3 saturating
  at 1.0 for ke_noreg at n0 on German/xgb, so claims restricted to k<=3 may look better than the full ranking; rbo/ov5/ov10/rel_l2 are reported next to it.
* *Units/scale.* All outputs are probabilities (same scale for every model/explainer). The reference for d>16 lr/xgb/mlp
  is a PE run with 64*n0 (not 64x the realised cost of other explainers; its realised cost is logged and reported).
  Exact xgb TreeSHAP in probability space is only approximate in shap (pilot: 0.025 max abs diff vs enumeration at d=8),
  so xgb references use enumeration/pe64, not TreeSHAP, except in stage `noise` where the deterministic explainer is the object studied.
* *Censoring.* Grid capped at 4 n0; "not reached" is reported as censoring. For d<=10 KernelExplainer at n>=2^d−2 is exact
  (identity check: max abs diff to enumeration 1.2e-8, pilot) so those cells are deterministic; stochastic regimes there are only the n0/16 (and n0/4 for d=10) levels.
* *Selection confounds.* No tuning; hyper-parameters fixed above; instances/background/split drawn from seeded RNG, no look at outcomes.
  The decision to drop pe at 4 n0 for d<=16 was taken from timing alone (PE ~5 s/run at d=8).
* *Replication.* Random components: split, model init, background draw, instance draw (seed s), explainer seed per run
  (SeedSequence of dataset, model, seed, instance, explainer, budget, run). H7 re-randomises the first four. The explainer
  seed is re-randomised across the R runs, which is what S1 measures.
* *Exact identities.* KernelExplainer(full enumeration, l1_reg=False) == exact enumeration (checked, 1.2e-8); RF TreeSHAP vs enumeration 3.9e-4 (float32 thresholds in sklearn).
* *Power.* N=60 instances, R=12 runs (66 pairs). Pilot SD of instance-level ov3 across instances: 0.05–0.16 where not saturated;
  CI half-width ≈ 1.96*0.1/sqrt(60) ≈ 0.025 so verdicts can separate S1 from 0.90 when it is outside 0.90±0.03. Verdict *inconclusive* is an expected outcome near the threshold.

## 3. Compute plan
* Host: cgroup quota 4 CPUs (nproc reports 40, measured wall/CPU ratio shows ≈4 usable cores) -> 4 workers.
* Pilot timing (CPU s per instance per run set, all configs): german/xgb ≈ 3.9, acs_employment/mlp ≈ 1.5, pima/rf ≈ 7.4 before dropping pe 4x.
  Estimated main grid ≈ 24–28 CPU-h (≈7 h wall on 4 cores), reference stage ≈ 3–4 CPU-h. Resources file quotes ≈24 CPU-h; any excess will be reported.
* Order: prep -> ref -> main (dynamic queue, longest cells first, one .npz per instance, resumable) -> `noise` -> analysis; `rep` (H7) after the main results are in.
* Jobs are started once, nohup, logged to /work/logs; no duplicate sweeps.

# Analysis plan (fixed before the Tier-1 grid finished; thresholds below were not tuned on its results)

Disclosure: while debugging the harness I looked at partial Pima/ACS/German outputs (n=5 test runs and the first finished
budget levels). Nothing in the rules below was adapted to them; rules were written against the Outline claims C1–C5.

## Units and uncertainty
- Unit = instance. Cell = (dataset, model, model seed, explainer, budget). Pooled statements average per-instance
  quantities over instances; CIs are percentile cluster bootstraps (2000 resamples) over instances, with model seeds
  as the outer cluster when ≥3 seeds are pooled (resample seeds, then instances within seed). Per-instance
  proportions (R reruns) use Clopper–Pearson.
- Reference phi*(x;B), recorded per cell in `ref.npz` and in `grid.csv` (`ref_kind`): exact enumeration (d≤12; the German d=16 subset and the
  ACS-public d=18 cell for XGBoost, run as separate reference jobs), interventional TreeSHAP for the random forest (exact for its probability
  output), closed-form-quality converged reference (two independent antithetic-permutation runs, 2000 permutations each, SE stored) for
  LR/MLP at d≥16 and for XGBoost at d=20 and d=262. **Found during the work:** shap's interventional TreeSHAP for XGBoost explains the
  *margin* (log-odds) output and its back-transform is not the Shapley value of the probability game we audit (the game is non-linear in the
  margin); those cells' references were therefore replaced by enumeration / converged references, and every accuracy number uses the
  replaced ones. Cells still carrying a TreeSHAP reference for XGBoost are marked `ref_kind=treeshap` in `grid.csv` and are not used for accuracy.
- Dimension curve: German restricted to the first d∈{8,12,16,20} attributes (`german@d`), ACS tasks of native d=10 (ACS income) and d=18
  (public coverage), Arrhythmia d=262 stress cell (small n, R).
- Budget = masked-input model evaluations (coalitions × |B|, |B|=50); cost columns report measured evaluations and seconds.

## Read-outs
top-k set recovery (k=1,3,5), strict and ε-tolerant (a set S is ε-correct if min_{j∈S}|phi*_j| ≥ (1−ε)·max_{j∉S}|phi*_j|, ε=0.1);
sign agreement on phi*'s top-k; Nogueira stability of top-k sets across the R reruns (repeatability); pairwise agreement of top-k sets
(repeatability); RBO (p=0.9); relative L2 (median reported where phi* is near 0). **Reliable at (k, δ)**: per-instance
r̂_k = fraction of reruns whose top-k set equals phi*'s ≥ 1−δ (δ=0.05 primary; 0.10 sensitivity).

## Decision rules (one primary read-out per claim; no multiplicity correction across C1–C4, which are separate claims with separate evidence
(ruling of `idea-repo`); Holm–Bonferroni only for the paired explainer-vs-explainer comparisons, which are many)
- **C1 supported** iff (a) on the non-enumerable cells (d>11) the reliable fraction at the shipped default is bounded away from
  both 0 and 1 (95% CI ⊂ (0.05, 0.95)) in a majority of cells, and (b) AUC of the **plug-in z** (gap/SE from the run) for classifying
  instance-level unreliability exceeds the AUC of the raw margin gap/‖phi‖ by a paired-bootstrap CI excluding 0.
  **Not supported (negative result)** iff reliable fraction CI lower bound ≥ 0.95 in all non-enumerable cells (single run fine at
  default, with the stated boundary) or the AUC difference CI contains 0. Otherwise **depends** (stated by cell).
  Reported alongside: true-SE z (SE from independent reruns), k and ε and δ sensitivity.
- **C2**: empirical B*(x) = smallest grid budget with r̂_k ≥ 0.95 (right-censored if none); predicted B*(x)=c σ²/gap² from the
  in-run SE at the middle budget (c fitted once on a held-out model seed). Supported iff Spearman ρ CI excludes 0 and the
  spread (IQR in log2) of empirical B* exceeds 1 (one budget step); bias floor reported where rerun error plateaus.
- **C3**: per instance, d_est (1−pairwise agreement among reruns at default) vs d_bg (background resampling, 20 resamples, exact/TreeSHAP
  target) vs d_re (retrain, ≥10 seeds, accuracy within 1 AUC point of seed-0). Primary test: paired bootstrap of the mean
  per-instance difference d_est − d_bg and d_est − d_re, by d; statement "below / comparable (CI within ±0.02) / above".
- **C4**: P(top-k of the delivered run = phi*'s top-k | certified at 1−δ), per arm, estimated on **fresh reruns** (a certificate issued by one
  run is scored by the run's own delivered top-k against phi*, never by a quantity fitted on that run; the fresh-rerun repeatability
  P(a second independent run returns the same set | certified) is reported next to it). Arms: (a) Covert–Lee SE rule on the run's plug-in
  covariance (boundary pair; Bonferroni over the k(d−k) comparisons; and over the L looks), (b) split-half agreement of two halves of the
  paired sample, (c) SHAP@k-style confidence-interval separation stopping on permutation contributions (CLT radii; Bonferroni over d
  features and looks), (d) fixed budget. All arms are *looks of one nested run* (`src/adaptive.py` stores, at budgets {¼,½,1,2,4}× default, every
  quantity each rule needs; a stopping rule depends on the first t looks only, so applying it afterwards is exactly running it online).
  The pitfalls are isolated by rule variants: single-look z vs max-t (multiplicity), fixed-look vs stop-at-first-certified (optional stopping),
  selected-pair plug-in z vs the same z on an independent half (winner's curse). **Over-certifies** iff upper 95% CI < 1−δ; **calibrated**
  iff the CI contains 1−δ or lies above; cost = mean evaluations at stopping, compared with the fixed budget that reaches equal reliability.
- **C5**: bias share = share of the shipped default's top-k disagreement with phi* that remains with sampling noise removed (top-k of the
  mean over the R reruns, residual variance/R) next to the same quantity for `l1_reg=False` at the same budget; excess error of the default over
  `l1_reg=False` per instance with a paired bootstrap CI; reported for d>11 cells (the default enumerates exactly for d≤11).
- Sensitivity always reported: k∈{1,3,5}, ε∈{0,0.1}, δ∈{0.05,0.1}.

## Not run / scope (see results/STATUS.md for the live list)
FT-Transformer/ResNet (dropped), RF only on German, 4× budget (not 16×) only on a 30-instance subset, no SamplingExplainer run,
Arrhythmia as a small stress cell.

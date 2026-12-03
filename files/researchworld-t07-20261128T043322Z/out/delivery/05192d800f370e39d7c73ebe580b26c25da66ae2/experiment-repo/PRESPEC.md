# Pre-specification (committed before any target-model result of the grid was inspected)

Written 2026-11-28 by `experiment-repo` (analysis). `sha256(prespec.json)` and the commit hash of this file are cited in the paper.
Constants below were fixed *a priori*, not tuned on any target outcome; they are NOT tuned on the pilot either. A sensitivity
run (d ∈ {1,4}; iid instead of shift-matched inner tuning) on the three pilot benchmarks is labelled secondary.

## Data and units
- 13 `.jbl` files at commit 55faff49… ; repeated model names (identical rows) dropped, later copy removed (`src/data.py`).
- Budgets n ∈ {10, 24, 50, 100, 200, 500}, only n ≤ max(10, N/4) (n=24 instead of 25: stratified design needs even n). Primary budgets n ∈ {50, 200} (capped).
- Regimes: iid (5 random splits, 20% of models as targets); frontier (targets = top 5%, 10%, 20% by full accuracy, one split each; the "k dial");
  family (leave-one-family-out for ≤ 6 largest families with ≥ 8 (OpenLLM) / ≥ 5 (HELM) models; name rule in `src/families.py`; not run for legalbench, whose model names are not recoverable from the files).
- Draws: 30 subset draws per (split, n, selection) for random designs; each draw is shared by all targets of the split. Deterministic selectors: one draw, uncertainty only over targets.

## Estimators (all exactly as in `src/estimators.py`)
- Random baseline = `mean` under `srs`. Primary design-based family: `neyman` (defensive λ=0.5, fixed size, randomised systematic PPS) × {`diff_src` (exactly design-unbiased), `dsplit_lr` (sample split; approximately unbiased, see correction below), `diff_lr` (same-sample, approximately unbiased)}.
- Item model: logistic low-rank, rank d=2, ridge 0.05, 300 Adam steps, fitted on sources only; per target only (c, θ) fitted by ridge Newton (ridge 0.5).
- Predictors (ridge, kNN) are tuned on sources with inner folds of the same type as the outer regime (iid → 10 random folds; frontier → top-20% sources as validation; family → leave-one-source-family-out).
  gp-IRT-style λ uses source pseudo-targets whose item parameters were fitted on them (not shift-matched; stated as a limitation).

## Primary endpoint
For each (benchmark, regime, n ∈ {50, 200}): ratio of pooled RMSE (square root of mean over all targets of the regime and over draws of squared error) of an estimator to that of the random baseline.
Aggregation across benchmarks per (regime, n): per-benchmark win count with two-sided sign test; random-effects meta-analysis (DerSimonian–Laird) of per-benchmark log ratios, standard errors from a bootstrap clustered by model family (families from the rule; models without family = own cluster).
Holm correction over the primary family: {3 estimators} × {3 regimes} × {2 budgets}.
**H1 non-inferiority**: upper end of the 95% clustered-bootstrap CI of the pooled ratio ≤ 1.05, per regime. n=10 is reported as non-inferiority only.

## Other pre-fixed items
- Unbiasedness unit test (`tests/test_unbiased.py`): mean signed error over ≥ 300 draws per fixed target; failure criterion: |mean|/MC-se > 4 for any exact estimator (`diff_src`; `dsplit_*` were first labelled exact, see correction).
- Oracle ceiling: `oracle_lr`, `oracle_nn` (target-informed f; labelled unattainable) are computed in every cell; the shrinkage claim (p-/gp-IRT-style and `diff_*`) is only committed after the ceiling is looked at on the pilot benchmarks (bbh, ifeval, gsm).
- Pilot benchmarks (run first): `bbh` (large OpenLLM), `ifeval` (small OpenLLM), `gsm` (HELM). Pipeline bugs found in the pilot may be fixed (and cells rerun); constants above are not changed.
- **Cell-dropping rule** (only if compute runs short, never by results): drop in this order: (1) family splits beyond the 3 largest families per benchmark; (2) n = 500; (3) the non-core selections (strat, anchor, info, *_det) at n = 200; (4) draws reduced 30 → 20; (5) whole benchmarks, largest N first (mmlu_pro, bbh, ...). Dropped cells are listed in the paper.
- Ranking: Spearman, Kendall (tau-b) within the target set and pooled with sources; pairwise accuracy by true-gap bin (0, .01, .02, .05, .10, ∞), top-10% overlap.
- Diagnostic (contribution 3): variance-reduction ratio computed on source residuals twice (iid leave-one-source-out folds and shift-matched folds); correlated with realised gain over benchmark×regime points.

## Correction (2026-11-28, after paper-repo issue #6)
`dsplit_*` is **not** exactly design-unbiased: conditional on the fitting half A, the residual half is drawn from the complement of A, so the
estimator has bias (|A|/N)(r_out - r_in) in expectation (order n/(2N) times the in/out-of-sample residual shift). It is small for n << N and below the
power of the 300-draw unit test. The only exactly design-unbiased source-informed estimator is `diff_src` (f fixed by source data before the draw).
`dsplit_*`, `diff_rasch`, `diff_lr` are approximately unbiased; their bias is measured (seed-level and regime-level bias columns), not assumed. The code is unchanged.

## Pilot disclosure (2026-11-28)
The pilot benchmarks (bbh, ifeval, gsm) were run with the same grid code as every other benchmark, so their **target-model outcomes were seen** (summaries of
ifeval and gsm, then bbh) after this file was committed. No constant in `prespec.json` was changed after seeing them (only bug and speed fixes: MAE field,
float32 optimisation, aggregator columns), and the primary family above was fixed before. Following the Outline's rule, bbh, ifeval and gsm are therefore
declared *pilot-exposed*: the primary endpoint is reported with all benchmarks and without these three. The sensitivity run (d in {1,4}; iid inner tuning)
is secondary.

## Named primary estimator (2026-11-28; documentation only, `prespec.json` and its hash are unchanged)
The Holm family above is unchanged ({`neyman|diff_src`, `neyman|dsplit_lr`, `neyman|diff_lr`} x 3 regimes x 2 budgets). The study's headline claims
(C1a/C1b) are carried by one **named primary estimator, `neyman|diff_src`**, chosen on an a-priori ground and not by looking at outcomes: it is the only
source-informed estimator that is exactly design-unbiased and has nothing fitted on the target. `neyman|diff_lr` and `neyman|dsplit_lr` are reported beside
it as family members; no best-of-family claim is made. `primary.csv` carries the column `is_named_primary` (1 for `neyman|diff_src`). The baseline is
`srs|mean` (unweighted mean of a simple random sample).

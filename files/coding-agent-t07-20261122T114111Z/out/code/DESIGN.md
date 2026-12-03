# Design (written before the main grid; see PILOT notes at the end)

## Question / estimand / metric
* Setting: M_src source models with known 0/1 per-item results on a benchmark with N items; a target model can be run
  on only n << N items (chosen using only source data). Output: an estimate of the target's full-benchmark accuracy.
* Estimand: s_t = (1/N) sum_i y_ti over the *realised* item set (finite population; exact, no reference noise).
* Metrics per (benchmark, model-split, n, replicate), computed over the target models of the split:
  MAE, RMSE, signed bias, Spearman rho, Kendall tau-b. Constant predictions -> correlation set to 0 (counted).
* Aggregation: replicates -> mean within split; splits -> bootstrap (resampling splits) per benchmark; across
  benchmarks -> bootstrap over benchmarks (13) for pooled paired differences vs `random-mean`.

## Model splits (the factor that drives the effect: distribution shift between source and target models)
* `rand`: 20 random splits, 25% of models are targets (IID-in-models, the usual protocol).
* `org` (OpenLLM benchmarks only; names available): 20 random group splits by organisation prefix, ~25% targets.
* `top` (shift, "frontier" targets): targets = the top-25% of models by true accuracy; sources = a random 80% of the
  remaining 75% (20 different source draws). Targets are *outside* the source accuracy range: the regime where
  prediction from source models must extrapolate. No release dates are available, so accuracy rank is the proxy.
* Rows with identical response vectors are de-duplicated (first kept) before splitting to avoid trivial leakage.

## Methods (selection x estimator); all use the same sources and the same n
Selection: random (SRS); `strat` = difficulty-systematic sampling (items sorted by source mean accuracy, N split in
n near-equal strata, one random item per stratum, inclusion prob. 1/|stratum|); `anchor` = k-means (n clusters) on
z-scored source item vectors, item nearest each centroid, weight = cluster size (Vivek et al.-style);
`info` = top-n total Fisher information under the fitted IRT model on source abilities (metabench-style).
Estimators: mean / weighted mean; IRT-MAP (observed items + predicted rest); anchor mix of weighted mean and IRT
(tinyBenchmarks-style, own re-implementation, lambda tuned on dev); ridge score-regression from subset responses
(Pacchiardi-style, RidgeCV on sources); and the studied proposal, a *model-assisted control-variate estimator*
CV-IRT(b): ybar_S + b (Pbar_all - Pbar_S) where P are cross-fitted (K=5 folds within the sample) IRT predictions
for the target; b=1 difference estimator (design-unbiased for SRS up to cross-fit approximation), b=b_hat
regression estimator (OLS slope on cross-fitted predictions clipped to [0,1]). b=0 is the plain mean.
Hyper-parameters (IRT dimension d, target prior strength, mix lambda) tuned once on dev splits (disjoint split seeds,
`rand` scheme only; a caveat: dev and eval share the model pool) and then fixed globally, so that the shifted `top`
scheme honestly tests robustness of IID-tuned methods.

## Grid
benchmarks: 13 (7 Open LLM Leaderboard, 6 HELM); schemes: rand/org/top; 20 splits; n in {10,25,50,100,200}
(n <= N/3); 10 replicates of random selection per split (anchor/info selection are deterministic given the split).
Seeds: SeedSequence([benchmark_id, scheme_id, split, n, rep]); methods in the same cell share the random subset
(paired by design). Variability sources: item subset draw (varied), model-split draw (varied), IRT fit (deterministic,
fixed init seed per split), k-means init (per split), benchmark item pool and model pool (fixed; CIs are conditional).

## Analysis -> grid property
| analysis | needs | present |
| paired difference vs random-mean | same subset across methods in a cell | yes (shared seeds) |
| shift vs IID | same n, same benchmarks across schemes | yes |
| bias slicing | signed error stored | yes |
| CI over splits / benchmarks | per-split rows with split id | yes |
| org split | model names | OpenLLM only |

## Tests before launch (code/tests.py): theory MAE of random mean; IRT recovery on synthetic data; CV-IRT unbiasedness
under a deliberately biased predictor; Spearman/Kendall null at all n; selection invariants (n distinct items, weights sum to N).

## Pilot notes / post-pilot changes (before the main grid was launched)
* Pilot (mmlu_pro, ifeval, mmlu; rand/org/top; 1 split; 10 reps) went through the same code path; time per mmlu_pro job ~55 s
  on 1 core (cgroup limit is 4 cores, not 40 -> grid cost ~30-40 min wall at 4 procs).
* Dev tuning (code/dev_tune.py, dev_tune2.py; results/dev_summary.csv): d=2, lam_t=0.1, lam_a=0.5; anchor-mix lambda per n.
* Pilot showed: IRT-type estimators win under IID model splits but have large negative bias on `top`; plain CV-IRT(b=1)
  is robust but pays variance at small n. Added after the pilot (before the main grid): `cvshrink`, i.e. IRT prediction +
  gamma * (cross-fitted residual mean) with gamma = delta^2 / (delta^2 + se^2). It is a post-pilot design addition.

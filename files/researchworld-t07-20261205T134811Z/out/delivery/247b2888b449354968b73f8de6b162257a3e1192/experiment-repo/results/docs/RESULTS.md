# RESULTS — what each headline result is computed on

Computed on: 13 benchmarks (4 development: gpqa, gsm, ifeval, musr; 9 confirmation), regimes R/X/S (all) and F (OpenLLM only),
budgets f in {0.02, 0.05, 0.10} primary; ours = `latent/pirt`, published = `anchor/pirt` (frozen, `results/freeze.json`).
Intervals: within benchmark, bootstrap over target families x subset draws; across benchmarks, DerSimonian-Laird with Hartung-Knapp t
(k = 9 confirmation; conditional on the fixed model pool). Files and columns: `results/README.md`. Code revisions: `results/PROVENANCE.txt`
(engine files hash-identical across revisions except the zero-variance ridge guard, which touches only the source-count ablation).

Pooled over the 9 confirmation benchmarks, log MAE ratio of ours vs random items + plain mean (negative = better), 95% interval
(`results/contrast.csv`, `contrast_id == i`, metric `mae`):

| regime | f=0.02 | f=0.05 | f=0.10 |
|---|---|---|---|
| random | -0.41 [-0.54, -0.28] | -0.31 [-0.43, -0.19] | -0.25 [-0.38, -0.12] |
| similarity | -0.25 [-0.40, -0.09] | -0.21 [-0.36, -0.06] | -0.18 [-0.34, -0.02] |
| extrapolation | -0.21 [-0.35, -0.08] | -0.09 [-0.18, -0.01] | -0.10 [-0.21, +0.01] |
| family_name (OpenLLM, k=4) | -0.31 [-0.42, -0.21] | -0.27 [-0.52, -0.02] | -0.20 [-0.49, +0.08] |

Negative / null findings, to be reported as found:
- The gain is in the level (MAE/RMSE), not in the ranking: Spearman/Kendall differences vs random/mean are ~0 in random, similarity and
  family regimes, and slightly negative in extrapolation (Kendall -0.03 to -0.07, intervals exclude 0 at f=0.05, 0.10).
- Pairwise accuracy on pairs with gap above the frozen threshold: no difference except random f=0.02 (+0.013); in extrapolation only 3 benchmarks
  have such pairs (`inconclusive`).
- The gain shrinks with budget and in extrapolation at f=0.10 and family_name at f=0.10 the interval includes 0.
- Contrasts of ours against the published baseline (`anchor/pirt`) and against the in-sample residual estimator (`random/diff_naive`)
  are in `results/contrast.csv`/`contrast_vs_reference.csv` (log MAE ratio, positive = ours worse). In extrapolation at f=0.02 both are
  positive with intervals containing 0 (vs published +0.145 [-0.124, 0.414]; vs naive +0.065 [-0.066, 0.196], k=9): no advantage shown there.
- Synthetic coverage of the cross-fitted estimator is below nominal at n=10 (0.86-0.90): `results/synthetic.csv`.

## Brief rev 10: where the gain comes from (K9), and the mechanism worlds (K11)

Everything here is exploratory and read after the frozen confirmation: the 9 confirmation benchmarks were looked at for the route
contrasts, none were selected, and 120 pooled cells per set were examined (not multiplicity-corrected). Development rows (4 benchmarks) are not
independent of the choice of the frozen estimator and are labelled so in `results/k9_full.csv`. Intervals: family x draw bootstrap within
benchmark; across benchmarks DerSimonian-Laird with Hartung-Knapp (k = 9, or 4 for family_name, 4 on development); conditional on the fixed
model pool. Log MAE ratios on the same targets, negative = first method better.

Route table (`results/k9_full.csv`, `cell == pooled`, `kind` fixed design or estimator; k9_table.py printout lists them all):
- Design effect at the plain mean, strat/mean vs random/mean: -0.17 to -0.26 in every regime and budget on confirmation, all intervals exclude 0
  (family_name f=0.05: upper -0.00); latent/mean vs random/mean is similar (-0.14 to -0.23). Development: same sign and size in 12 of 12 cells but
  6 of 12 intervals include 0.
- Predictor effect at a fixed design (p-IRT vs plain mean): random design -0.40 / -0.30 / -0.23 (random regime, f = 0.02 / 0.05 / 0.10), but at
  the stratified design -0.23 / -0.10 / -0.03 and at the latent design -0.22 / -0.12 / -0.04: it is clearly helpful only at f = 0.02 (and
  0.05) in the random and name regimes and not in similarity (strat f=0.02 -0.07 [-0.16, +0.03]) or extrapolation (strat -0.01 / +0.04 / +0.13).
  The interaction (strat minus random predictor effect, contrast 6 = (4) - (3)) is positive (the predictor helps less once the design is
  stratified): confirmation +0.15 to +0.24 in all 12 pooled cells, intervals exclude 0 in 11 of 12 (the exception is the name regime at
  f = 0.02, [-0.009, +0.320]); development: positive in 12 of 12, intervals exclude 0 in 3 of 12. (An earlier version of this file computed the
  *sum* of the two predictor effects, a sign error in `paired_double` (`experiment-repo`#9); corrected, only contrast 6 changed, every other row is identical.)
- Extrapolation at f = 0.10 at fixed design: p-IRT vs mean at the latent design is +0.13 [-0.02, +0.28] (strat +0.13 [-0.03, +0.30]); the
  +0.16 penalty of the frozen method vs strat/mean is a contrast that changes design and estimator together (descriptive, `d1`). The
  development counterpart of that confounded contrast is -0.016 [-0.17, +0.14] (not reproduced); the fixed-design contrasts have the same sign
  on development (-0.04 to -0.07, intervals include 0). The extrapolation penalty is therefore not established on development.
- Ours (latent/pirt) vs published (anchor/pirt): positive (ours worse) but intervals include 0 at f = 0.02 in all regimes, extrapolation
  +0.14 [-0.13, +0.41]; at f = 0.10 random -0.05 [-0.09, -0.01] is the only interval that excludes 0.
- Direction between sets: `results/k9_direction.csv` (103 of 120 pooled cells share the sign of confirmation and development). The development
  predictor effects are 2-3 times larger than on confirmation (e.g. random design -0.76 / -0.58 / -0.48), widely interval-covered by 0 at f <= 0.05.

Mechanism worlds (`results/synthetic_mech*.csv`, `synthetic_fitted*.csv`; 60 replications per stylised cell, 40 per fitted world, 200 simulated sources in the stylised worlds and 100 in the fitted worlds (40 of them held as inner-tuning targets), 60 targets):
- Fitted worlds (items and abilities fitted to each of the 13 matrices; the K7 diagnostics are read there): the predictor effect at a fixed design grows with
  the effective rank of the world's response matrix (4-factor predictor lf4: Spearman -0.58 to -0.85 between the effect and eff_rank in all 12 shift x f x design cells, bootstrap intervals over the 13
  worlds all exclude 0; negative effect = larger gain) - "grows with effective rank", not "grows with strong low-rank
  structure"; with the effective rank of the real matrix the correlation is -0.4 to -0.6 with intervals that include 0. For the Rasch (k = 1)
  predictor the correlation is -0.28 to -0.59 and the interval includes 0 in all 12 cells (`synthetic_fitted_rank_corr.csv`, predictor column).
- In-range vs shifted (ability shifted +2 sd along the leading axis): the predictor effect is smaller when shifted in 12 of 13 fitted worlds
  at f = 0.02 (paired difference +0.32 [0.20, 0.44], lf4, strat design). It does not reproduce the real cross-benchmark pattern in the
  extrapolation regime (rank correlation fitted vs real 0.04-0.23, intervals include 0), while the random regime agrees (0.90 [0.58, 1.00] at f = 0.02).
- Misspecified world (miss1: guessing floor, 30% non-monotone items): no in-range / shifted difference (the predictor gain persists under shift),
  which contradicts the shift clause of "predictor conditional on structure and range" in that world.
- Retraction rule of the Brief: not triggered for the 4-factor predictor (correlation interval excludes 0, difference in shift present in 12 of 13 worlds); for the Rasch predictor the
  rank-correlation criterion (interval contains 0) is met in all 12 cells, and miss1 contradicts the shift clause: whether the statement
  is withdrawn for the frozen predictor is for `idea-repo` to decide; the evidence supports it only for the 4-factor predictor in well-specified worlds.
- Cross-fitting condition (`synthetic_crossfit*.csv`): with the t_{n-1} interval the cross-fitted estimator still under-covers at n = 10 (0.92 in the stylised worlds); coverage
  by effective df / n is in `synthetic_crossfit_by_df.csv`.
- Anchor Points on gpqa/musr (`results/anchor_diagnostic.csv`; development, random regime, n = 100): not a convergence defect (5 starts / 300
  iterations vs the shipped 1 start / 25 give the same MAE; raw item vectors no better), no empty clusters; gpqa has no near-constant items and a
  uniformly negative bias (-0.03 vs random/mean MAE 0.035), musr 8.8% near-constant items and 29 effective anchors (max cluster weight 0.15):
  a few heavy clusters on low-signal benchmarks, so the weighted mean has more error than the plain mean there. Description, not a proven cause.

K5b, near-gap pair accuracy (post hoc, descriptive; `results/k5b.csv`): ours (latent/pirt) minus random items + plain mean, pairs with true gap 0.5-1.5 x sqrt(2) x SRS sd at the
budget, family x draw bootstrap, pooled with Hartung-Knapp over benchmarks with >= 100 band pairs. Confirmation: random regime +0.032 [+0.016, +0.047] at f = 0.02 (the only
one of 12 cells whose interval excludes 0), +0.016 [-0.003, +0.034] at 0.05, +0.010 at 0.10; name regime +0.021 / +0.014 / +0.009 and similarity +0.008 / +0.008 / +0.009, all
intervals include 0; extrapolation -0.017 / -0.008 / -0.013 with only 3 benchmarks with >= 100 band pairs (`inconclusive`). Development: same sign in 12 of 12 cells
(extrapolation negative in both sets), larger but with intervals that include 0 in all 12 (random +0.070 [-0.041, +0.181] at 0.02 on 4 benchmarks; 7 of the 12 are `inconclusive`: fewer than 4 benchmarks with >= 100 band pairs). The sensitivity bands (0.5-1, 1-1.5, 0.5-2) and the
frozen-type 'above 1' band show the same pattern at smaller size (above 1: random f = 0.02 +0.007 [0.000, 0.013]).

K10, target-side second stage (exploratory; specified after the confirmation benchmarks were read; `results/k10_*.csv`, `k10_choice.json`): strat design; estimate = fN + lam * rcf,
with fN the predictor's mean over all N items, rcf the design-weighted mean of the 5-fold cross-fitted residuals on the target's own n answers, lam = (1 - tau) clip(cov/var, 0, 1) + tau n/N
(cov/var: weighted covariance of answer and cross-fitted prediction over the weighted variance of the cross-fitted prediction), form `resid`, tau = 0.75 chosen on the 4 development benchmarks
(`k10_dev_selection.csv`: mean log MAE ratio vs the better of strat/mean and latent/pirt -0.0044; `resid_t1.0` 1e-5; the `ppi` forms about +0.35), applied once to the 9 confirmation benchmarks.
Replay of the stored cubes reproduces their mean/irt0/pirt predictions to 1e-3, except bbh R1 (1.1e-3; run with `--tol 3e-3`). Confirmation, pooled log MAE ratio vs strat/mean: negative in 11 of 12 cells, the exception
extrapolation f = 0.10, +0.072 [-0.044, +0.187], so it does not remove the extrapolation cost at 10%; vs latent/pirt -0.03 to -0.10 in extrapolation and within about +-0.06 elsewhere. Exploratory, not a confirmation of the source-side lambda-hat claim.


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

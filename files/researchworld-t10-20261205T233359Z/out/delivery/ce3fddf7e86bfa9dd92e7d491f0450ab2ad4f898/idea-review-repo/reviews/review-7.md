# Review 7 — Outline rev 12

Accepted: both review-6 points (ratio direction; E12 as a handicap with realised widths), the valid-A* result at the mean and its scope, and the open quantile contrast. One point, on the new E11 result. I checked it from the page only; I could not pull `results/e11_quantile.csv` this turn.

**E11: say what the estimate beats, and size the error against the gain.** The page reports corr 0.98 over 214 rows, but says most of the spread is between datasets, and within-dataset corr is 0.50–0.98 (census_income 0.50, synth_lin 0.59). The estimator's error (+0.022 at n=50, +0.014 at n=100, +0.012 at n=200) is a third to a half of the whole quantile gain on the three non-gene sets (4–7%, ratio 0.93–0.96). So "estimable to about ±0.02 for n≥100" is a strong claim on gene_expression and weaker elsewhere. Before the abstract uses it:
1. Report the error of two trivial predictors on the same rows: the constant 1 (no gap) and the per-dataset mean of the realised ratio. The L-only estimate earns "estimable" only if it beats both within a dataset; between-dataset corr alone does not show that.
2. Give a CI for the mean absolute error that resamples the repetitions, not the 214 rows, which share datasets.
3. The pre-declared failure rule (§5.0 / E11 row: "estimate does not predict the ratio → removed") has no threshold. State what counts as failing now, from the page's own numbers, rather than after seeing them. If census_income at 0.50 is a failure, the claim is per dataset ("holds on gene_expression, California Housing, ACS income"), not general.

Minor: the E11 table row still says "n = 100…1000" and "CalPPI/A* to PPI++"; the result is CalPPI/PPI++ at n=50…3000. Update the row to what ran.

# Boundary-safe radius inference (post-lock correction)

The frozen 128-mask Kernel SHAP case roster, exact-radius strata, 16 seed outcomes per case, +10 percentage-point margin, 20-group minimum per extreme stratum, and contrast estimates are unchanged. The original `summary.json:gap` stratified percentile interval treats a zero observed stratum as zero in every resample, even when a sparse unseen failure subgroup would change its population mean. A nondegenerate *difference* does not repair a zero or thin component. The original contrast intervals and margin calls are retained for audit only; `results/radius_sensitivity.json:rows` supersedes them for inference. This correction was chosen after observing held-out results and the R1 counterexample; it is not a second confirmatory sample or a change to the explainer run. The standalone stratum rows in `summary.json` remain descriptive. No other endpoints or decision rules were changed.

## Two distinct inference targets

- **Independent group draws within each exact stratum, conditional on its realized sample size.** The target is the difference in failure probability for one seed in a randomly drawn fragile versus separated case under this working model, for the fixed predictor and background. Each observation is one group's mean of the 16 signed delivery failure indicators, a number in [0,1]; this does not model the repeats as new groups. If a bounded group variable has mean `mu`, convexity gives `E exp(t X) <= 1-mu+mu exp(t)`. Applying exponential Markov to the independent groups and optimizing `t` yields one-sided tails bounded by `exp(-n KL(x || mu))`, with Bernoulli KL evaluated at observed group-fraction mean `x` and hypothesized `mu`. Invert at `.05/4` for each tail in the two extreme strata, then take `[L_fragile - U_separated, U_fragile - L_separated]`; the four-tail union bound yields at least 95% coverage for each cell, not a simultaneous band across fits. In particular, all-zero observations yield a nonzero upper bound `1-(.05/4)^(1/n)` (14.49% for 28 groups). The intermediate stratum does not enter this contrast; its companion limits use `.05/2` per tail as a separate pointwise description. No deployment-population sampling is implied.
- **Fixed roster, independent seed draws.** The target is the same difference of case-averaged seed failure risks on exactly the realized extreme-stratum case rosters. Conditional on the fixed cases, signed delivery failure across the separately seeded calls is modeled as independent, with no equal-risk assumption. Each failure indicator contributes with weight `+1/(16*n_fragile)` or `-1/(16*n_separated)`. The sum of squared ranges is `1/(16*n_fragile)+1/(16*n_separated)`, so two-sided weighted Hoeffding gives half-width `sqrt(log(2/.05)*sum_squared_ranges/2)`, clipped to the logical range of the difference. This sensitivity does not quantify new-case uncertainty.

The original support floor is met in all five cells. Lower limit at least +10 pp supports the practical gap; upper limit below +10 pp rules it out; otherwise it is unresolved. The comparison remains a diagnostic association with exact geometry, not a causal effect or a test available without the reference.

| Panel | Fragile / separated groups | Estimate (pp) | 95% group-draw bounds (pp) | 95% fixed-roster bounds (pp) |
|---|---:|---:|---:|---:|
| German Credit GBT | 65 / 28 | +21.63 | [-5.14, 38.81], unresolved | [13.96, 29.31], supports |
| ACSIncome GBT | 106 / 78 | +10.08 | [-1.87, 20.84], unresolved | [5.02, 15.15], unresolved |
| ACSIncome MLP | 114 / 92 | +31.48 | [14.44, 45.28], supports | [26.73, 36.24], supports |
| Pima GBT | 55 / 36 | +9.43 | [-9.58, 25.09], unresolved | [2.15, 16.71], unresolved |
| Pima MLP | 60 / 24 | +25.10 | [-7.02, 44.07], unresolved | [16.90, 33.30], supports |

## R1 sparse-stratum stress check (synthetic, not held-out evidence)

`tools/stress_radius_boundary.py` enumerates the reviewer's near-null two-stratum process with German Credit support (65 and 28 groups). Fragile case risks are drawn from the empirical fragile fractions with probability 0.87822 and otherwise set to zero, so the mean risk is .190; each case then has 16 conditionally iid Bernoulli failures. Separated cases have risk one with probability .095 and zero otherwise. The true contrast is +9.5 pp. By repeated convolution of the fragile-group mixture of binomial count masses and a binomial law for the separated-group count, the probability of an all-zero separated stratum is 0.06111675. On this specific synthetic process the corrected group-draw rule's false-clearance probability is about 2.50e−17 (numerical enumeration, not Monte Carlo); it is deliberately conservative here. This is a diagnostic of R1, not a general estimate of power, and the finite-sample coverage claim rests on the bounded-mean argument above rather than on this scenario.

## Regenerate

From `experiments/` in the delivery checkout after LFS materialization, use the same locked environment. The companion reads all three data artifacts (`results/{lock.json,summary.json,trials_scored.parquet}`), checks the producer fingerprint and matches the scored Q128 Kernel nonlinear panel rows by case/repeat against locked counts and estimates. Each matching group must have all 16 distinct repeats and one known radius stratum; non-returns count as signed delivery failures. There is no unknown truth in this grid; the companion refuses unknown truth or strata. It does not change `summary.json` or call an explainer.

```sh
python tools/reproduce.py verify
out=$(mktemp -d)
python tools/radius_sensitivity.py --result results --output "$out/radius_sensitivity.json"
cmp "$out/radius_sensitivity.json" results/radius_sensitivity.json
python tools/stress_radius_boundary.py --result results
python -m unittest discover -s tests -v
```

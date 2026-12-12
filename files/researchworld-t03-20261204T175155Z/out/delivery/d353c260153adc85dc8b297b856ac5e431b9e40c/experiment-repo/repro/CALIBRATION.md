# Operating threshold with sparse case-level failures

This sensitivity analysis adds no cases, fitted models or explanation draws. The datum for inference remains the fraction `X_i` of a held-out case's 24 runs that jointly pass (signed top-1 label correct and relative L1 error at most 0.10). The estimand is the mean case fraction under the fixed-model, fixed-background audit design. All 72 empirical rates are unchanged. The original percentile bootstrap describes spread, but its percentile tails may not be calibrated for sparse failures; use the bounded-case limits for calibrated pointwise claims about the illustrative 95% operating threshold, under independent case sampling.

## Bounded-case calculation

For a proposed mean `p` in `(0,1)`, set `E_plus(p)` to the equal-weight mean, over fixed `t = 1/200, 2/200, ..., 199/200`, of `product_i [1 - t + t X_i/p]`. Each factor is nonnegative. Under independent case fractions and the null mean ≤ `p`, each product has expectation ≤ 1: multiply the expected factors (or use AM-GM if independent case means differ and average at most `p`). The fixed mixture therefore also has expectation ≤ 1. Markov's inequality bounds false rejection at 0.025 when `E_plus(p) > 40`. For the other direction use `E_minus(p) = E_plus(1-p)` on `1-X_i`, testing mean success ≥ `p`. Log-domain monotone inversion gives one bound per tail; both together give a conservative pointwise 95% interval by a union bound. In `calibrate.py`, below/above is decided by the respective test at `p=0.95`; equality is unresolved. The bets were fixed, not selected by maximizing evidence or changed to reach a particular conclusion. This validity uses the independent-case model, not independence of seeds, pairs or 72 settings, and does not account for training or background variation or multiple comparisons.

An exact Bernoulli null diagnostic assigns 5% probability to a case that always fails and 95% to a case that always passes. The population average is exactly 95% at `n=192`. The ideal percentile case bootstrap (including the original all-zero/all-one boundary fix, but no Monte Carlo quantile noise) falsely declares above for 0–4 failing cases with probability 3.446%; the bounded mixture declares above for 0–1 cases, with probability 0.059%. This example illustrates possible bootstrap anti-conservatism and bounded-test conservatism; it is not a fitted null distribution for the actual results. `results/summary/operating_null_check.json` also records the opposite tails. The independent-case bound is theoretical; the binary diagnostic is not its proof.

## What changed

| Nominal path-pair setting | Percentile above / below / unresolved | Bounded case above / below / unresolved |
| ---: | ---: | ---: |
| 2 | 2 / 15 / 1 | 0 / 15 / 3 |
| 4 | 8 / 7 / 3 | 6 / 5 / 7 |
| 8 | 15 / 0 / 3 | 13 / 0 / 5 |
| 16 | 18 / 0 / 0 | 17 / 0 / 1 |

Nine classifications changed, all from above or below to unresolved. The two initial lowest-cap ACS forest passes (Leverage and Permutation, empirical 97.18% and 96.98%) do not clear the calibrated lower limit (94.07% and 93.90%). At the highest cap, empirical rates still range from 97.50% to 99.91%, but German/MLP Permutation is unresolved: 97.50% empirical, 96.25% percentile lower limit and 94.385% bounded-case lower limit. The other 17 have bounded-case lower limits greater than 95%. Thus the improvement with the tested budget grid remains, but **“every configuration clears 95% at the highest cap” is sensitive to interval choice**. Do not read an unresolved cell as failure to meet the target, nor any clearance as a simultaneous or case-specific guarantee. The nine changes and all intervals are in `operating_calibration.csv`; the counts are in `operating_calibration_overview.csv`.

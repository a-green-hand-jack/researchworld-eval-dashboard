# Methods compared (content of Table 1)

All conformal methods are *split* conformal: the predictor ŷ(x) is fixed (trained on the training part), extra information is fitted on the fit set, the threshold is the ⌈(n+1)(1−α)⌉-th smallest calibration score (+∞ if the rank exceeds n); region = {y in simplex : score(y, ŷ(x)) ≤ threshold}. Code: `code/src/cpc/methods.py`, `code/src/cpc/scores.py`.

| name in files | score s(y, ŷ) | extra information (fit set) | guarantee | notes |
|---|---|---|---|---|
| split-L2 | ‖y−ŷ‖₂ | none | marginal, finite-sample | baseline |
| split-TV | ½‖y−ŷ‖₁ | none | marginal | for one-hot y equals LAC (P5) |
| split-Hel | √(½Σ(√y−√ŷ)²) | none | marginal | for one-hot y equals LAC (P5) |
| split-KL | KL(y‖ŷ) = Σ y log(y/ŷ) | none | marginal | no zero replacement needed (0·log 0 = 0, ŷ > 0); for one-hot y equals LAC (P5) |
| split-Ait | ‖clr(y)−clr(ŷ)‖₂ with additive zero replacement (ε = 10⁻³ unless stated) of y and ŷ | none | marginal | the only score whose results depend on ε in our runs |
| split-LNL2 | ‖y−ŷ‖₂ / σ̂(ŷ), log σ̂ linear in log ŷ | σ̂ regression on fit set | marginal | locally normalised |
| mond-S1-L2 / mond-S2-L2 | L2 | group cut points (terciles of entropy / of min component of ŷ) from fit set; per-group thresholds | marginal and per group (Mondrian) | S1 = entropy, S2 = min component |
| HPD-Dir | −log Dir(y; κ̂ ŷ) | κ̂ by maximum likelihood on the fit set (y zero-replaced) | marginal | conformalised density region |
| ellipsoid | Mahalanobis distance of y−ŷ | global residual covariance (pseudo-inverse on the sum-zero subspace), fit set | marginal | multi-output conformal |
| Dir-credible | −log Dir(y; κ̂ ŷ), threshold from the fitted model (Monte Carlo, 300 draws per point) | κ̂ on fit set | **none** (non-conformal negative control) | must miss the target if the protocol works |
| split-L2+fit | L2 | calibrated on cal ∪ fit | marginal with n = n_cal + n_fit | control for n_cal+n_fit |
| LAC / APS / RAPS (C5) | classifier conformal on one-hot labels | RAPS (λ, k_reg) chosen on the fit set to minimise set size at the target | marginal | `code/src/cpc/classif.py` |

Predictor tracks (synthetic): "arith" cross-entropy fit of the mean (default, the Aitchison-unfavourable track), "logratio" OLS in clr coordinates (track B).

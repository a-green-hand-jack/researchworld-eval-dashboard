# Definitions of the scores and methods (what is estimated on which split)

Notation: y = observed composition, p̂ = predicted composition, K = components, α = 0.1. Every score is used as a split-conformal
score: the threshold is the ⌈(n+1)(1−α)⌉-th smallest calibration score. "Diagnostic split" D is disjoint from the calibration split
C and the test split; every fitted quantity below uses D only. Code: `compconf/scores.py` (scores, β̂), `compconf/factorial.py`
(geometry × scale), `compconf/runner.py` (Mondrian variants of E2/E7).

| id in the tables | definition (one sentence) |
|---|---|
| `euclid` (`euc`) | ‖y − p̂‖₂ (power transform γ = 1). |
| `hellinger` (`hel`) | ‖√y − √p̂‖₂ (γ = ½; the factor ½ or 2 is irrelevant to conformal). |
| `aitchison_d1e-4` (`ait`) | ‖clr(y_δ) − clr(p̂_δ)‖₂ with y_δ = (y + δ)/(1 + Kδ), δ = 1e-4 (other δ named in the id); p̂ is also δ-replaced. |
| `power_γ` | ‖T_γ(y) − T_γ(p̂)‖₂ with T_γ(u) = (u^γ − 1)/γ, γ fixed. |
| `S_gamma_hat` (`pw`) | `power_γ` with γ̂ = clip(1 − β̂, 0.1, 1), β̂ the slope of log RMS(y_ik − p̂_ik) on log mean p̂ over 20 equal-count bins of the pooled (image, component) pairs with 1e-3 ≤ p̂ ≤ 0.2, **computed on D only** (frozen estimator; `beta_hat` in `scores.py`, defaults of the E2 runs use `pmax` = 0.2). |
| `M_gamma_hat` | `S_gamma_hat` with a Mahalanobis form: r = T_γ̂(y) − T_γ̂(p̂), score √(rᵀ Σ̂⁻¹ r), Σ̂ = covariance of r on D plus ridge 1e-3·tr(Σ̂)/K·I (`maha_score`). |
| `local_norm` (`loc`) | ‖y − p̂‖₂ / σ̂(p̂), where log σ̂(p̂) is a ridge fit (λ = 1e-3·n_D on all six coefficients, intercept included, features unstandardised) of log ‖y − p̂‖₂ on the six features [1, log min_k p̂_k, (log min_k p̂_k)², H(p̂), H(p̂)², log ‖p̂‖²₂] (H = entropy), **fitted on D only**; in the factorial the same fit is done in the geometry of the score (residual norm of T_g). |
| `dirichlet_conf` (`dirnll`) | −log Dir(y_δ; c·p̂) with y_δ the δ = 1e-6 replaced y, where the single concentration c is the maximum-likelihood value of the Dirichlet(c·p̂) likelihood over D (bounded line search on log c in [log 0.5, log 1e6]); the score is a negative log-density (not a distance), so its set is the Dirichlet HPD region of the fitted model made conformal. |
| `hpd_dirichlet` (`hpd`) | the *non-conformal* parametric 90% Dirichlet(c·p̂) HPD region with c fitted on D; a point is covered iff its log-density is ≥ the α-quantile of the log-density of 300 draws from Dirichlet(c·p̂) (foil, not a conformal method). |
| `ilr_plugin` (`ilrG`) | non-conformal Gaussian plug-in: Mahalanobis distance of the clr (δ = 1e-4) residual under the covariance of the clr residuals on D, covered iff ≤ the χ²_{K−1} 90% quantile (foil). |
| `euc_mond`, `pw_mond` (Mondrian, E2/E7) | the same score with a separate conformal threshold in each of three bins of ‖p̂‖₂ (terciles of the calibration split), i.e. a per-bin split-conformal quantile; the bins use p̂ only. |
| `{g}.xa2`, `{g}.xa3` (factorial) | ‖T_g(y) − T_g(p̂)‖₂ / σ̂(x), with log σ̂(x) a ridge fit (λ = 1e-3·n_D, unpenalised intercept, standardised features) of the log residual norm in the same geometry on a degree-2 / degree-3 polynomial of the true covariates x = (x₁, x₂) (the "x-aware" scale model; x₃ is excluded, hence `pe` and `hmis` have structure it cannot see), fitted on D. |
| `{g}.loc` (factorial) | as `local_norm`, in geometry g. |
| `{g}.orc` (factorial) | the same score with the oracle σ(x) = exp E[log ‖T_g(y′) − T_g(p̂(x))‖ \| x], y′ drawn from the generator at the true p(x) (Monte Carlo, 64 draws for K = 3, 40 for K = 10), p̂ the (fitted or oracle) predictor; no fitting. |
| `{g}.mxa` (factorial) | Mondrian on terciles of the `xa2` σ̂(x): the **un-normalised** score with a separate threshold per tercile (terciles of the calibration σ̂). |
| `{g}.mcls` (factorial) | Mondrian by argmax class of p̂ (a separate threshold per class), un-normalised score. |
| `v2.none` | the geometry chosen by the discrete decision rule v2 (Brief rev. 4) from the diagnostic split, un-normalised score. |
| `nullperm.{g}.{s}` | the same score with the calibration scores' ranks randomly permuted among the calibration+test pool, i.e. exact-conditional-null coverage with the replicate's own geometry correlation; used to calibrate the permutation null of R_G. |

Diagnostic quantities. *Excess gap* = max over slices of |coverage − (1−α)| minus the median of the same statistic simulated under exact
conditional coverage (c ∼ Beta(k, n+1−k) per slice, 100 draws; `exc_*`). *Q* = size-weighted mean over the slices of a family of
(cov_s − (1−α))² minus its null expectation E[c(1−c)/n_s + (c−(1−α))²]. Slice families: `min` (5 bins of the smallest predicted
component), `ent` (3 entropy terciles), `cls` (K argmax classes), `x` (quartiles of x₁ and of x₂), `xg` (4 × 4 grid in x₁–x₂), `x3` (bins of x₃);
`exc_all` is the maximum over min, ent, cls, x (as in E2) and `exc_allg` the maximum over all six. `vol_ok` = share of test points
whose importance-sampling log-volume estimate has effective sample size ≥ 50; a log-volume is the mean over only those points.

# Theory: how well can k benchmarks predict the rest? (statement, assumptions, proof sketch)

All scores are standardised per benchmark (training mean 0, sd 1). Code: `code/synth.py` (synthetic check), `code/theory_real.py`
(real matrices), `code/hbp/core.py` (`greedy_A`, `Gaussian`), `code/hbp/fa.py` (factor analysis with missing data).

## Model and assumptions

A model's score vector is `x = W z + e`, `z ~ N(0, I_r)`, `e ~ N(0, Psi)`, `Psi = diag(psi_1..psi_N)`, with loadings `W` (N x r) and
`||w_c||^2 + psi_c = 1` (unit-variance benchmarks). `psi_c` is the part of benchmark c that no other benchmark explains
(benchmark-specific variance + evaluation noise); `r` is the number of latent skills. A *new* model is drawn from the same
distribution; the evaluator runs the benchmarks in `J` (|J| = k) and predicts the benchmarks in a target set `T` (T and J disjoint).
Assumptions: (A1) the Gaussian low-rank-plus-diagonal model with known (W, Psi); (A2) the new model comes from the same
population as the history (no shift); (A3) all benchmarks in J are observed. Parameters are later *estimated* from M historical
models (that adds estimation error; see "Limits").

## Statement

**Proposition 1 (exact error of the Bayes-optimal predictor).** Given x_J the posterior of z is N(m_J, P_J) with
`P_J = (I + sum_{j in J} w_j w_j^T / psi_j)^{-1}`, the optimal predictor is `x_c_hat = w_c^T m_J`, and for c not in J
`E (x_c - x_c_hat)^2 = psi_c + w_c^T P_J w_c`.
Hence `MSE(J; T) = mean_{c in T} [psi_c + w_c^T P_J w_c]`, with k = 0 giving `1` (the column-mean predictor) and every J giving at
least the floor `psi_bar_T = mean_{c in T} psi_c`. *Proof:* Gaussian conditioning; the error of x_c given x_J is the posterior variance of
`w_c^T z` plus the independent noise variance `psi_c`.

**Corollary 2 (identifiability, k >= r).** If psi -> 0 the excess error `w_c^T P_J w_c` vanishes for all targets iff every
`w_c` (c in T) lies in the row space of `W_J`; for generic W this needs k >= r. With noise, k < r leaves `r - k` directions of
`P_J` at (nearly) their prior value 1 (excess ~ (r-k)/r of the explained variance for balanced W), so the error curve has a knee at k ~ r.

**Proposition 3 (balanced design: floor + r/k decay).** If the selected benchmarks are balanced and homogeneous, i.e.
`sum_{j in J} w_j w_j^T / psi_j = (k (1-psi_bar) / (r psi_bar)) I_r` (psi_c = psi_bar), then `P_J = (1 + k kappa)^{-1} I` with
`kappa = (1-psi_bar)/(r psi_bar)` and
`MSE(k) = psi_bar + (1-psi_bar) / (1 + k kappa)  ~  psi_bar (1 + r/k)` for k >> r psi_bar/(1-psi_bar).
The number of benchmarks needed to be within a factor (1+eps) of the floor is `k*(eps) = r (1/eps - psi_bar/(1-psi_bar))  ~  r/eps`,
**independent of the noise level to first order**: noisier benchmarks have a higher floor, not a larger k*. *Proof:* substitute into
Proposition 1 and solve `MSE <= (1+eps) psi_bar` for k.

**Remark 4 (random vs structured design).** For a random J (benchmarks drawn uniformly) `E[sum w_j w_j^T/psi_j] = (k/N) sum_c w_c w_c^T / psi_c`, the
balanced matrix of Proposition 3 *in expectation*; because `M -> M^{-1}` is matrix-convex, Jensen gives `E P_J >= (E[...] + I)^{-1}`: random
designs are no better than the balanced design and pay a fluctuation penalty that is largest for k ~ r (an unlucky J misses a
skill direction) and shrinks as k grows. Hence the predicted gap between structured and random selection closes for k a few times r
(hypothesis H1), and is zero when r = 1 (a single direction, every informative benchmark is equally good up to psi).

**Remark 5 (greedy A-optimal design).** `greedy_A` adds the column that most reduces the total conditional variance of the remaining
columns, `gain_j = ||C[:, j]||^2 / C[j, j]` (C = current conditional covariance). A-optimality is *not* submodular in general, so we
claim no worst-case approximation ratio; we check greedy against the exhaustive optimum on 2400 small instances (N = 14, k <= 5,
`results/greedy_vs_opt.csv`).

## What the experiments check

* `theory_synthetic.csv`: for (structure in {dense, block, hetero}, r in {1,2,4,8}, psi in {0.1,0.3}, M in {60,300}, N = 40, 20 seeds) the closed
  form of Proposition 1 with the *true* parameters vs the measured error of the fitted pipeline (FA-EM on M models, then selection, then
  Gaussian conditioning) on 1000 fresh models; and the same formula with the *fitted* parameters.
* `theory_real.csv`: the formula with FA parameters fitted on each real matrix (r = 1..8; in-sample, so optimistic) vs the held-out error
  curve of the real protocol; spectra in `spectra.csv`, `eigenvalues_real.csv`.

## Limits of the theory (stated, and measured where possible)

(i) Gaussian low-rank model; real score matrices are bounded, skewed and heterogeneous (accuracies, nDCG, Spearman, ...).
(ii) Parameters are estimated from M models: the estimated `W` is noisy (error of order N r / M in the covariance), so measured error exceeds
the formula, most for large r, small M (synthetic grid M = 60 vs 300 measures this).
(iii) Real held-out models are not exchangeable with the history (families, time): the formula is a lower bound when the model is correct and
nothing more under shift (leave-family-out experiments).
(iv) Missing cells in the history change the fit, not the formula.

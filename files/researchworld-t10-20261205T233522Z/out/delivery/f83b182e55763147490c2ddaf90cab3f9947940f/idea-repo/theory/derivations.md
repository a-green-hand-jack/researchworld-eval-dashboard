# Derivations for the appendix (answer to `idea-repo`#4)

Owner: `idea-repo`. Status of each statement is marked **[proved]** (short proof below, standard
moment conditions), **[classical]** (cited, not claimed), **[first order]** (valid to O(1/n) with the
stated assumptions; second-order terms are not controlled) or **[assumption]**. Numerical checks of
the first-order statements: `theory/check_sieve_cost.py` (output in `check_sieve_cost_output.csv`);
`experiment-repo` re-checks them in E1/E5 on its own grid.

## 0. Setting and notation

n labeled rows (X_i, Y_i), N unlabeled rows X_j, M = n+N, r = N/n; iid from one population
(labels missing completely at random, MCAR); frozen f; Z = f(X) (or Z = (X, f(X))); finite second
moments (fourth moments where a variance estimator is discussed). Target θ = E[Y].

g(Z) = E[Y|Z], ε = Y − g, σ² = E Var(Y|Z) = Var(ε). Because ε is mean-zero given Z it is
uncorrelated with every function of Z. Write g = μ + β(f − E f) + r(Z) with
β = Cov(Y,f)/V_f = Cov(g,f)/V_f, so r is centred and uncorrelated with f (the L2-projection of g on
span{1,f}); V_f = Var f, V_r = Var r, ρ = V_r/σ², B = β²V_f/σ². Var g = V_r + β²V_f.

## 1. (a) The three variances and the gap  **[proved]**; the bound itself **[classical]**

**PPI++.** θ̂_λ = mean_L(Y − λf) + λ mean_U(f). The two means are independent, so
Var θ̂_λ = Var(Y − λf)/n + λ²V_f/N. Y − λf = ε + (g − λf) and ε ⟂ functions of Z, hence
Var(Y − λf) = σ² + V_r + (β − λ)²V_f (r ⟂ f). Minimising
[σ² + V_r + (β−λ)²V_f]/n + λ²V_f/N over λ: −(β−λ)/n + λ/N = 0, so λ* = βN/(n+N), and

  Var_PPI++(λ*) = (σ² + V_r)/n + β²V_f/(n+N).

**Efficient (pooled AIPW).** θ̂_eff = mean_{L∪U} g(Z) + mean_L(Y − g(Z)). The labeled row i enters
both averages, but Cov(g(Z_i), ε_i) = 0, and a direct expansion of the per-row influence
(1/n)(Y−g) + (1/M) g on labeled rows and (1/M) g on unlabeled rows gives
Var = σ²/n + Var(g)/M = σ²/n + (V_r + β²V_f)/(n+N). This attains the semiparametric bound when
the law of Z and the law of Y|Z are unrestricted and labelling is MCAR **[classical]** (Robins–
Rotnitzky–Zhao 1994; Zhang–Brown–Cai 2019; Chakrabortty–Cai 2018): the tangent space is saturated, so
the influence function is unique and no regular asymptotically linear estimator has smaller
variance. We state it as classical and do not reprove it.

**Gap.** Var_PPI++ − Var_eff = V_r/n − V_r/(n+N) = V_r·N/(n(n+N)); in units of σ²/n it is
ρ·N/(n+N) = ρ r/(1+r). It is zero iff V_r = 0 (for N>0), i.e. iff g is affine in f (for Z = f; for
Z=(X,f): iff g is affine in f and does not depend on X). In particular PPI++ is efficient at
every n, N then; and there is no "pooling gain" separate from V_r.

**Width ratio (efficient / PPI++, same Wald construction)**, exact in the asymptotic variances:

  ω(n,N) = sqrt(1 − ρ r / ((1+r)(1+ρ) + B)).

The gap fraction ρ r/((1+r)(1+ρ)+B) increases in r, so its limit N→∞, 1 − ω → 1 − 1/sqrt(1+ρ)
(width ratio 1/sqrt(1+ρ)), bounds the possible gain at every (n,N). The Brief's "≤ ~1.3 %" is this
bound with the pilot ρ.

**Unscaled Cross-PPI form** (λ=1 for ĝ: mean_U ĝ + mean_L(Y−ĝ), ĝ → g):
Var = (V_r + β²V_f)/N + σ²/n. It exceeds the efficient variance by Var(g)·n/(N(n+N)) (it does not
rescale the unlabeled average). Against PPI++ it can be better or worse:
Var_PPI++ − Var_unscaled = V_r(N−n)/(nN) − β²V_f·n/(N(n+N)), positive iff
V_r(N² − n²) > β²V_f n². (So "worse than the pooled form" always; "worse than PPI++" only when V_r is small relative to β²V_f, or N ≤ n.)
The Brief and the paper should say "worse than the pooled form", not "worse than PPI++".

## 2. (b) Cross-fitted pooled interval: validity and variance-estimator consistency  **[proved sketch]**

Estimator. Split the labeled rows into K folds L_1..L_K (sizes n_k, weights w_k = n_k/n). Fit ĝ_k
on L∖L_k. Put ĥ_i = ĝ_{k(i)}(Z_i) on labeled rows and ḡ = Σ_k w_k ĝ_k on unlabeled rows:

  θ̂ = (1/M)[Σ_L ĥ_i + Σ_U ḡ(Z_j)] + (1/n)Σ_L (Y_i − ĥ_i).

**Assumption A.** ĝ_k → h* in L2(P) in probability for some fixed h* (h* = g if the learner is
consistent; h* = the best sieve approximation if not); n_k → ∞ (N may be any size ≥ 1 relative to n);
Y has fourth moment and ĝ_k is bounded or converges in L4 (for the variance estimator).

**Linearisation.** With δ_k = ĝ_k − h*, and the oracle estimator θ̂_{h*} that uses h* in place of ĝ,
algebra gives θ̂ − θ̂_{h*} = (N/M)·[ mean_U δ̄ − Σ_k w_k mean_{L_k} δ_k ], δ̄ = Σ w_k δ_k.
Conditionally on the training data, mean_{L_k} δ_k has mean b_k = E[δ_k(Z)] (L_k is independent of
ĝ_k) and conditional variance ≤ ‖δ_k‖²_2/n_k; mean_U δ̄ has conditional mean Σ w_k b_k (U independent of
the labeled data) and variance ≤ ‖δ̄‖²_2/N. **The biases Σ w_k b_k cancel exactly** because the unlabeled
rows use the w-weighted average of fold models; what remains is O_p(‖δ‖_2/√n) = o_p(n^{-1/2}).
Hence θ̂ = θ̂_{h*} + o_p(n^{-1/2}); no rate condition and no Donsker condition is needed, only L2 stability
of the learner (this is why the average-of-fold-models form is the one to use; with a single refit model on
the unlabeled rows the bias terms do not cancel).

**Consequences.** (i) θ̂ is asymptotically unbiased and normal for any stable learner, with
variance V(h*) = n·Var[(Y − h*)/n + h*/M]+ N·Var(h*)/M² (per-row influence, see §1 expansion), so
the Wald interval is asymptotically valid at nominal level whether or not h* = g. (ii) If h* = g it
equals σ²/n + Var(g)/M, the efficient value. (iii) The variance estimator
V̂ = n·s²_L(φ_i) + N·s²_U(φ_j), with φ_i = (Y_i − ĥ_i)/n + ĥ_i/M on labeled rows and φ_j = ḡ(Z_j)/M on
unlabeled rows (s² the sample variances within each group), is consistent for V(h*): conditionally on
the training folds, the within-group averages of φ², φ and the products converge by the weak law
because ‖ĥ − h*‖_2 → 0 and the 4th moments are finite (|‖·‖_2 differences| ≤ ‖ĥ−h*‖_2). The same
argument with 1/n_k-sized folds gives the usual DML result. [Assumption] The CLT for θ̂_{h*} (iid
sums of finite variance) and Slutsky then give the Wald interval's asymptotic coverage. The paper
should say: validity is asymptotic, for a fixed number of folds K, with MCAR labels and an L2-stable
learner; finite-sample coverage is what E3/E6/E7 measure.

## 3. (c) Cost of learning g with a linear sieve; closed-form crossover  **[first order]**

Sieve: ĝ = ψ(Z)'γ̂, ψ = (1, ψ̃) with q non-constant functions that **include f itself**
(so q−1 are the extra, recalibrating functions), g ∈ span ψ (else replace V_r by the
captured part of V_r), least squares on the n_tr = nφ training rows, φ = (K−1)/K.
Assume homoscedastic Var(Y|Z)=σ²; otherwise replace q by q_eff = tr(Σ_ψ̃^{-1} E[ε²ψ̃ψ̃']) / σ².

**Cost of the sieve.** From §2, θ̂ − θ̂_g = (N/M) Σ_k w_k (ψ̃̄_U − ψ̃̄_{L_k})'Δ_k, Δ_k = γ̂_k − γ (slope part; the
intercept cancels). To first order Δ_k = Σ_ψ̃^{-1}(1/n_tr) Σ_{i∉L_k} ψ̃_i ε_i. Splitting into
T1 = ψ̃̄_U'Δ̄ and T2 = Σ_k w_k ψ̃̄_{L_k}'Δ_k, with Δ̄ = Σ w_kΔ_k ≈ the full-sample LS error:
Var T1 = σ²q/(nN); T2 is a sum over pairs (j,i) with i outside j's fold,
E T2² = σ² q/(n n_tr); T1 ⟂ T2; both uncorrelated with the oracle term. Hence

  Var θ̂ ≈ σ²/n + Var(g)/M + (N/M)² (σ²q/n)(1/N + 1/(nφ)),
  i.e. relative to σ²/n:  1 + (ρ+B)/(1+r) + q κ(r,φ)/n,   κ(r,φ) = r(1 + r/φ)/(1+r)².

This is a closed form with **no fitted constant**: c = κ(r,K) (e.g. K=5: κ = 0.56 at r=1, 0.89 at r=3,
→ 1/φ=1.25 as r→∞; as K→∞, κ = r/(1+r)). Cross-fitting costs the factor (1+r/φ)/(1+r) ∈ [1, 1/φ].

**Cost of PPI++ with estimated λ.** θ̂_λ̂ − θ̂_λ* = −(λ̂ − λ*)(f̄_L − f̄_U), λ̂ ≈ β̂ N/M, β̂ the labeled
OLS slope (in-sample, not cross-fitted). With a = β̂ − β, b = f̄_L − f̄_U jointly asymptotically
normal, E[a²b²] = Var a·Var b + 2Cov(a,b)² (Isserlis). With res = Y − β f − const,
Var a = E[res² f̃²]/(nV_f²), Var b = V_f(1/n+1/N), Cov(a,b) = E[res f̃²]/(nV_f). Relative to σ²/n:

  cost_PPI++ ≈ (1/n)[ τ r/(1+r) + 2 κ₃ r²/(1+r)² ],
  τ = E[res² f̃²]/(σ² V_f), κ₃ = E[res f̃²]²/(σ² V_f²).

When g is affine and the errors are homoscedastic, τ = 1 and κ₃ = 0 (cost r/((1+r)n), the φ=1, q=1 case
of the sieve formula). τ and κ₃ are computable from the full pool or from the known synthetic law.
The skew term κ₃ is the in-sample correlation between f̄_L and β̂ (absent for the cross-fitted sieve).

**Crossover.** Recalibration (pooled sieve) beats PPI++ when its variance is smaller:

  ρ r/(1+r) > [q κ(r,φ) − τ r/(1+r) − 2κ₃ r²/(1+r)²]/n,

  n* = [ q_eff κ(r,φ)(1+r)/r − τ − 2κ₃ r/(1+r) ] / ρ,   with κ(1+r)/r = (1+r/φ)/(1+r).

For τ=1, κ₃=0: n* = [ q (1+r/φ)/(1+r) − 1 ] / ρ  (φ=1: n* = (q−1)/ρ, independent of r). **This replaces the
Brief/Outline heuristic n* ≈ c(k−1)(σ²/V_r)(1+r)/r**: the learning cost also vanishes with r (it is a
difference between unlabeled and labeled means), so r enters only through cross-fitting; the (1+r)/r factor
was wrong. Here ρ = V_r/σ² is that of the sieve (known exactly in synthetic E5; in E4 the full-pool value).
Assumptions: first-order in q/n (second-order terms inflate the cost; see check below), sieve contains g,
bounded well-conditioned basis, ε independent of Z (or q_eff, τ from sandwich forms), Wald variance (the
finite-sample correction of an interval, t-quantile or bootstrap-t, is a separate layer).

**Two estimators, two crossovers.** The in-sample pooled AIPW (one fit on all n labeled rows used on every
row; Zhang–Brown–Cai; valid for a fixed finite-dimensional sieve, which is Donsker) is the φ = 1 case:
cost qr/((1+r)n), crossover

  n*_insample = [ q_eff − τ − 2κ₃ r/(1+r) ] / ρ      (= (q−1)/ρ for τ=1, κ₃=0, independent of r),

whereas the cross-fitted form pays the factor (1+r/φ)/(1+r) ≤ 1/φ more and has
n*_crossfit = [ q_eff (1+r/φ)/(1+r) − τ − 2κ₃ r/(1+r) ] / ρ. Cross-fitting is the price of generality: it is what
makes GBM, isotonic and other non-Donsker learners valid (§2); for a low-dimensional linear sieve the
in-sample form is valid and shorter at small n. (For a sieve that contains g and homoscedastic ε the
in-sample cost has no extra in-sample covariance term, since E[ψ̃ε] = 0; with heteroscedastic ε or a
misspecified sieve it acquires a skew-type term like κ₃, which the Monte Carlo check below does not exercise.)
E5 and Table 2 run both; E5 compares each to its own n*.

**Constants are computed before the runs, never fitted.** `theory/constants.py` computes ρ, B, τ, κ₃ and q_eff
as weighted moments (Gauss–Legendre nodes for a known synthetic law; the full-pool rows, weights 1/len, for real
or constructed predictors with Var(Y|Z) estimated by a smoother of squared out-of-fold residuals) and the two
n*. For the design below it gives τ = 1.7857, κ₃ = 0.4 (the values that match the PPI++ cost), q_eff = q. The paper
reports, per E4/E5 cell, the predicted relative variance/width "formula minus cost" **recorded before any interval
run**, together with n*; a prediction made after seeing the interval results is labelled as such. For binary Y
and California housing (heteroscedastic) q_eff, τ, κ₃ come from the full-pool sandwich, not from the
homoscedastic shortcuts q, 1+ρ, 0.
Where n* ≲ 10 q (e.g. the design below, ρ = 0.5, gives n* ≈ 2–5) the first-order regime is exceeded and the
crossover is not tested there: E5 should use ρ ≈ 0.02–0.1 so that n* falls in the testable range n ≈ 30–300.

**Numerical check** (`check_sieve_cost.py`, f~U(−√3,√3), orthonormal Legendre sieve, g = 0.6P₁ + √0.5·P₂,
σ²=1, ρ=0.5, B=0.36, 10⁴ reps; paired deviation from the oracle estimator, units σ²/n; columns of
`check_sieve_cost_output.csv`):

| n | N | q | K | sieve cost: sim | formula | PPI++ cost: sim | formula (τ=1+ρ, κ₃=0) | with τ=1.785, κ₃=0.4 |
|---|---|---|---|---|---|---|---|---|
| 100 | 100 | 2 | 5 | 0.0119 | 0.0112 | 0.0114 | 0.0075 | 0.0109 |
| 100 | 400 | 2 | 5 | 0.0201 | 0.0192 | 0.0216 | 0.0120 | 0.0194 |
| 100 | 400 | 4 | 5 | 0.0441 | 0.0384 | 0.0206 | 0.0120 | 0.0194 |
| 100 | 400 | 4 | 10 | 0.0405 | 0.0348 | 0.0208 | 0.0120 | 0.0194 |
| 50 | 400 | 3 | 5 | 0.0861 | 0.0652 | 0.0471 | 0.0267 | 0.0443 |
| 200 | 200 | 4 | 5 | 0.0116 | 0.0112 | 0.0061 | 0.0037 | 0.0055 |
| 200 | 1000 | 4 | 5 | 0.0220 | 0.0201 | 0.0109 | 0.0063 | 0.0102 |

In-sample sieve cost (CSV columns `cost_insample_*`): simulated 0.0104, 0.0167, 0.0358, 0.0370, 0.0688, 0.0103, 0.0184
vs formula qr/((1+r)n) 0.0100, 0.0160, 0.0320, 0.0320, 0.0533, 0.0100, 0.0167 (same rows, ratio 1.0–1.3).
Sieve cost: simulated/formula = 1.0–1.3, larger at q/n = 6–8 % (second order, upward). PPI++ cost: the
naive sandwich-free formula under-predicts by ~1.7; with the sandwich τ and skew κ₃ of this design
the formula is within ~10 %. The total relative variances also agree (see the CSV). A Gaussian f with a raw
Hermite sieve of degree ≥ 3 gave sieve costs 2–6 × the first-order value at n ≤ 100 (heavy-tailed
leverage; second order, ∝ n⁻²): E5 should use a bounded, well-conditioned basis (Legendre on bounded f,
or splines), and report that heavy-tailed bases leave the first-order regime.

**Clip gap (shipped PPI++).** `ppi_py` clips λ̂ to [0,1]; the formulas above use the unclipped λ* = βN/(n+N),
which is > 1 iff β > 1 + 1/r (β = slope of Y on f, r = N/n) and < 0 iff β < 0. For fixed λ the PPI++ variance is
Var(Y − λf)/n + λ²V_f/N, a quadratic in λ with curvature V_f(1/n + 1/N) and minimum at λ*, hence **exactly**

  Var(λ) − Var(λ*) = V_f (1/n + 1/N)(λ − λ*)².

At λ = 1 (λ − λ* = (1 + r − βr)/(1 + r)), in units of σ²/n:

  clip gap = (V_f/σ²)(1 + r − βr)² / (r(1 + r))      [V_f/σ² = B/β²]

and at λ = 0 it is B r/(1 + r). It is exactly additive to the V_r gap, because both are differences from the
same minimum: Var_shipped − Var_efficient = ρ r/(1+r) + clip gap (in σ²/n), and it is nonzero when g is exactly
affine in f (V_r = 0). It is a population statement at λ*; the plug-in λ̂ fluctuates around λ*, so the realised
effect is smaller than the formula near the boundary β ≈ 1 + 1/r. `theory/constants.py: clip_gap` evaluates it;
the pool values (census_income β=1.375, gene_expression β=1.152, alphafold β=1.034) are in the Brief and were
checked against direct evaluation of the quadratic (agreement to machine precision).

## 4. What must be said in the paper about these results

- Proved here (short proofs): §1 (variances, gap, ω, unscaled form, clip gap of shipped PPI++); §2 (stability-only validity, exact bias
  cancellation, variance-estimator consistency, as a sketch under Assumption A).
- Classical, cited: the efficiency bound and the pooled AIPW/semi-supervised estimator; DML cross-fitting.
- First order, numerically checked: §3, for linear sieves only (the closed-form cost does not apply to GBM or isotonic,
  whose validity is §2; they are descriptive with an effective-df estimate). The crossover is a prediction with the stated tolerance
  (analysis fixes the factor; ≤ 2) and is not claimed beyond n ≳ 10 q.
- Not covered: heteroscedastic closed form (use q_eff, τ, κ₃ from sandwich formulas); non-sieve learners
  (isotonic, GBM: descriptive effective-df only); finite-sample coverage of Wald intervals.

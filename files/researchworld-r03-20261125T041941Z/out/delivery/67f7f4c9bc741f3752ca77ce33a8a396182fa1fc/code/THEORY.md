# Theory and its numerical checks

Model (per board, after the pre-declared transform to z-units): a new row x ∈ R^N satisfies
x = μ + Λz + ε, z ~ N(0, I_r), ε ~ N(0, Ψ), Ψ = diag(ψ_1..ψ_N); Λ ∈ R^{N×r} has rows λ_j.
S = the k revealed benchmarks, T = the benchmarks whose scores are inferred (T = C \ S, C = candidate set).
P_S = I_r + Λ_S^T Ψ_S^{-1} Λ_S (posterior precision of z), s_i = ‖λ_i‖²/ψ_i (single-benchmark signal-to-noise).
All numerical checks are in `src/theory_check.py` (seed 2026; outputs `results/theory/*.csv`; log of the
numbers quoted here in `results/theory/SUMMARY.md`). Everything below is for a *known* model unless stated; the
finite-history and misspecification versions are checked numerically only (T5, T5b) and are labelled so.

## T1 — exact excess error (known Λ, Ψ)
For j ∉ S the Bayes predictor x̂_j = μ_j + λ_j^T E[z | x_S] has
E (x_j − x̂_j)² = ψ_j + λ_j^T P_S^{-1} λ_j.
*Proof.* x_j − x̂_j = λ_j^T (z − E[z|x_S]) + ε_j; the two terms are independent, z | x_S ~ N(·, P_S^{-1}). ∎
*Check* (40 random models, 20 000 Monte-Carlo rows each): mean relative error of the target-averaged error 0.4 %
(max 1.6 %), worst per-target relative error 3.4 % (the Monte-Carlo noise level).

**Corollary (what is being minimised — the target-set correction).** Averaged over the *unrun* benchmarks the error is
E(S) = Σ_{j∈C\S} ψ_j + tr(P_S^{-1} G_{C\S}),  G_T = Σ_{j∈T} λ_j λ_j^T.
S enters through P_S **and** through the target set. The objectives of the usual designs ignore the second
dependence: D-optimal maximises log det P_S (information about z); fixed-target A-optimal minimises tr(P_S^{-1} G_C),
which still counts the excess error of benchmarks that were run (their error is in fact zero) and never prefers to
"spend" budget on benchmarks that are intrinsically unpredictable (large ψ_j). "Aout" minimises E(S) exactly
(greedy with exact one-step rank-one evaluation). When the ψ_j are heterogeneous, Aout and D/A choose
different sets, and D/A can be *worse than random* at moderate-to-large k (check H2 below).

## T2 — necessary condition on k (lower bound for any selection)
tr(P_S^{-1}) ≥ r² / tr(P_S) = r² / (r + Σ_{i∈S} s_i) ≥ r² / (r + Σ_{i≤k} s_(i)),
s_(1) ≥ s_(2) ≥ … the sorted s_i. *Proof.* Σ 1/μ_i ≥ r²/Σ μ_i over the eigenvalues μ_i of P_S (Cauchy–Schwarz);
tr P_S = r + Σ_{i∈S} s_i. ∎ Equality iff P_S ∝ I (balanced, orthogonal design).
If the target loadings are isotropic (G ∝ I) the factor-driven part of the error cannot fall below a fraction ε
of its no-information value unless Σ_{i≤k} s_(i) ≥ r(1/ε − 1), i.e.
**k_min(ε) = min{k : Σ_{i≤k} s_(i) ≥ r(1/ε − 1)}** (a necessary k that needs only the fitted s_i; it is compared with the
observed k at which skill saturates in the per-board tables, `results/tables/kmin.csv`).
*Check* (420 random (model, k) cases): bound held in all cases; bound / best-achievable trace has
median 0.67 (min 0.09, max 1.00) — tight for balanced designs, loose for strongly non-orthogonal ones.

## T3 — D-type greedy is (1 − 1/e)-optimal
f(S) = ½ log det P_S is the mutual information I(z; x_S); the marginal gain of adding j is
½ log(1 + λ_j^T P_S^{-1} λ_j / ψ_j), which is non-increasing in S (P_S grows), so f is monotone submodular with f(∅) = 0
and greedy attains ≥ (1 − 1/e) of the optimum (Nemhauser–Wolsey–Fisher 1978).
*Check:* 12 000 random submodularity inequalities, 0 violations; greedy/exhaustive ratio over 180 cases: min 0.944,
median 1.0 (guarantee 0.632).

## T3b — A-type (variance reduction) is γ-weakly submodular with γ ≥ 1/(1 + max_i s_i)   [derived here]
Let h(S) = tr(G) − tr(G P_S^{-1}) (fixed target set). It is monotone; it is not submodular in general (A-optimality is
not). Weak-submodularity ratio γ = min_{S,L} Σ_{e∈L} gain_e(S) / gain_L(S) (Das–Kempe 2011).
*Claim:* γ ≥ 1/(1 + max_{i} s_i).
*Proof.* Woodbury: P_S^{-1} − P_{S∪L}^{-1} = P_S^{-1}Λ_L^T (Ψ_L + Λ_L P_S^{-1} Λ_L^T)^{-1} Λ_L P_S^{-1}.
With K = Ψ_L^{-1/2} Λ_L P_S^{-1} Λ_L^T Ψ_L^{-1/2} ⪰ 0 (|L|×|L|) and W' = Ψ_L^{-1/2} Λ_L P_S^{-1} G P_S^{-1} Λ_L^T Ψ_L^{-1/2} ⪰ 0:
gain_L(S) = tr((I+K)^{-1} W'). For a singleton, gain_e(S) = W'_ee/(1 + K_ee), so Σ_e gain_e = tr(D^{-1} W'), D = diag(I+K).
Put R = D^{-1/2}(I+K)D^{-1/2} (unit diagonal). Then (I+K)^{-1} = D^{-1/2} R^{-1} D^{-1/2} and
gain_L = tr(R^{-1} W'') ≤ tr(W'')/λ_min(R) = Σ_e gain_e / λ_min(R), W'' = D^{-1/2}W'D^{-1/2}. So γ ≥ λ_min(R).
Finally R = D^{-1} + D^{-1/2} K D^{-1/2} ⪰ D^{-1}, so λ_min(R) ≥ 1/max_e(1+K_ee), and
K_ee = λ_e^T P_S^{-1} λ_e/ψ_e ≤ s_e because P_S ⪰ I. ∎
Consequently greedy A attains ≥ (1 − e^{−γ}) of the best fixed-target variance reduction (Das–Kempe; Elenberg et al. 2018).
*Check* (80 random models): γ_emp ≥ the bound in all cases (γ_emp min 0.66, bound mean 0.17 — valid but loose;
the guarantee it gives is 0.48–0.63, observed greedy/exhaustive ratio min 0.95, median 1.0).
**Aout has no such guarantee** (its objective is not monotone-submodular and the target set changes with S); it is
reported as a heuristic, compared with the exhaustive best subset on small boards and with the hindsight bound.

## T4 — crossover at k = r, width set by SNR (balanced orthogonal design)
r factors, each measured by m_f pure benchmarks with loading a and noise ψ (snr = a²/ψ): P_S is diagonal,
tr(P_S^{-1}) = Σ_f 1/(1 + m_f snr). Greedy-D realises the balanced design. For snr ≫ 1 one benchmark per factor
(k = r) captures almost all the factor-driven error; for snr ≪ 1 the transition is stretched to
k ≈ r (1/ε − 1)/snr (the T2 bound is attained here). *Check:* closed form = greedy-D trace for all k and 6 SNR values (exact to 1e−12).
Real matrices are not orthogonal: the empirical counterpart is the skill-vs-k curve and k_min(ε).

## T5 — finite history (numerical law; closed form not derived)
Estimating (Λ, Ψ) from M rows adds excess error that scales as c/M. *Check* (T5, T5c; N ∈ {20,30,40}, r ∈ {2,4,6},
snr ∈ {1,2,4}, k ∈ {2,4,8}, M ∈ {30..4000}):
the excess error (realised − known-model prediction) at M = 60 divided by that at M = 250 has median 4.14 (the 1/M law gives 4.17),
so the 1/M law holds in the resolvable range (M ≤ 250; beyond that the excess is below the 4 000-row Monte-Carlo noise).
The constant c = M·excess is ≈ 4.2 on average, independent of k and of M, grows with r (2.9 / 3.9 / 5.7 for r = 2 / 4 / 6) and falls with SNR (≈5.6–6.0 at snr 1; 2.8–3.5 at snr 4); weak dependence on N.
The heuristic (ψ̄/M)(r − tr P_S^{-1}) that I first proposed for c **fails**: it is k-dependent and 2–5× too small, so
no closed-form constant is claimed; practical rule: history needed for a fixed excess ε is M ≈ c/ε with c read from the table above.
Model-based predictive variance is calibrated for M ≥ 400 (realised/predicted ≈ 1.01–1.05, all settings) and
**over-confident at M = 40 (ratio 1.4)**, under 60 % missingness 1.07–1.10 (T5b).

## H2 (synthetic) — when does design beat random?
Known-Λ synthetic boards, N = 40, r = 5, heterogeneity het of log ψ (het 0 = homogeneous). Relative gain over random
(1 − err_design/err_random, mean over 30 models; `H2_design_vs_random_synthetic.csv`):
D-greedy +1 … +6 % at het = 0, **negative at k ≥ 8 as het ≥ 0.5 (−12 % at k = 16, het 0.5; −119 % at k = 24, het 2)**;
fixed-target A the same sign pattern; **Aout +9 … +53 % (het 0) and +60 … +99 % (het 2)** because it reveals the
unpredictable benchmarks directly. Design therefore beats random for the target-set-aware objective at every k and het,
while fixed-target criteria beat random only at small k or homogeneous noise; this is the synthetic prediction that
the real-board contrasts (C1) test.

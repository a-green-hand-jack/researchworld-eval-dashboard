# Pre-registration of the data-only diagnostic and the bias-aware interval (H6, H7)

Fixed before any evaluation cell (grid `e7`, fresh seeds, never used to tune anything) was generated.
Exploratory grids e1–e4 are not used to set thresholds below; the constants are chosen here a priori.

Notation. Unit i: assignment z_i, outcome y_i, exposure fraction g_i (treated share of neighbours),
p̂ = mean(z). Estimator under audit: REG-L (OLS on 1, z, g) (primary); the diagnostic is also evaluated
for REG-Q. "Bias" = E[τ̂ − τ] over assignments (measured per cell from replicates).

## D1 — extrapolation validation (primary)
1. Upper-tail check: fit the audited feature map on units with g ≤ q80 (80% quantile of g), predict the units with
   g > q80, Δ_up = mean(y − ŷ) over the tail, gap_up = mean(g | tail) − mean(g | fit set),
   s_up = Δ_up / gap_up, corner error e1 = s_up · (1 − p̂)  (error per unit exposure gap × the distance (1−p̂)
   from the data centre to the all-treated corner).
2. Lower-tail check: same with g < q20 against the fit set g ≥ q20; s_low = Δ_low / (mean(g|fit) − mean(g|tail)),
   e0 = s_low · p̂.
3. Score: with e1, e0 defined as (true − predicted) at the treated / control corner, the estimated bias of
   τ̂ (= predicted contrast − true contrast) is b̂ = e0 − e1; the diagnostic score is |b̂|. Units with tied g are kept on the fit side.

## D2 — spread over a model family
Spread = max − min of τ̂ over {REG-L, REG-Q, REG-G} (fixed feature sets). Score = spread / 2.

## D3 — curvature test
Fit REG-Q; ĉ₂ = coefficient of g²; se₂ = network-robust (dependence pattern: closed 2-hop neighbourhoods)
standard error. M̂ = 2|ĉ₂| + 4 se₂ (i.e. |h''| ≤ M̂, upper 2-sigma). Bound
B = M̂ · ((1 − p̂)² + p̂²) / 2   (the Taylor remainder bound at the two corners for |h''| ≤ M̂).

## Baselines
(a) leverage L alone (graph + design only; score L·σ̂_resid/√n, i.e. the iid standard error of τ̂),
(b) corner distance Z = sqrt(d̄(1−p̂)/p̂) alone.

## Evaluation (cells: grid e7, graphs ER/SBM/BA/WS at d in 5..80, p in {0.1, 0.25, 0.5, 0.75}, response family
of the Brief incl. 2-hop and threshold stress cases, σ_idio in {0, 0.5, 1})
* Cell level: Spearman rank correlation between the median over replicates of the score and the cell's measured |bias|
  (cells with |bias| ≤ 2 MC-SE excluded from precision/recall but kept in the rank correlation); the same for each baseline.
* Replicate level: Spearman between score and |τ̂ − τ|.
* Flag: "unreliable" iff score > 0.10 · max(|τ̂|, sd(y)) (D1, D2); actual positive := cell |bias| > 0.10 · (|β|+|γ|).
  Precision, recall, and AUC (threshold-free). Baselines get their best-possible threshold (oracle-favoured) to be fair to them.
* Failures (2-hop omitted, threshold mechanisms, all families extrapolating the same wrong way) are reported as such.

## Bias-aware interval
Primary: τ̂_REG-L ± (1.96 · se_sandwich + B)  (additive, B from D3), with se_sandwich the network-robust standard error.
Comparators: iid-OLS interval; sandwich interval; unit-pairs bootstrap percentile interval (B=200); block bootstrap by
Louvain clusters (B=200). Evaluate coverage of τ (replicates per cell) and mean width, by regime
(variance-dominated: |bias| ≤ 0.5·sd; bias-dominated: |bias| > 2·sd; between). A cell where coverage < 0.90 is reported as a failure.

---
# Amendment A1 (2026-11-23, committed before grids e11, e13, e17 exist; requested by idea-repo#7 after the e7 results F9)

Nothing in D1–D3, the flag rule, the thresholds or the bias-aware interval above is changed: grid e7 is analysed exactly as registered (`scripts/analyze_c6.py`).
A1 adds variants and new evaluation grids, each fixed here before its cells are generated. They are labelled "A1" wherever they appear.

**A1.1 — D1c (corner-mass tail).** Tails by observed corner mass instead of quantiles: treated tail `g ≥ 0.9`, control tail `g ≤ 0.1` (ε = 0.1);
a corner with fewer than 20 tail units (and ≥ 50 units outside) is "not in the support" and contributes 0; `d1c_cov` ∈ {0, 1, 2} counts the corners in the support (score NaN when 0).
Everything else as D1 (fit on the rest, error per unit exposure gap, scaled by (1−p̂) and p̂, score |e0 − e1|). Same flag rule as D1 (score > 0.10·max(|τ̂|, sd(y))) and positives as above.

**A1.2 — noise-aware D1.** `d1_se` = sqrt(se(e1)² + se(e0)²), se(e) = sd(residual)/√(n_tail)/gap × (1−p̂ or p̂) (iid; network dependence ignored: stated). Score = max(|b̂| − d1_se, 0). Flag threshold as D1.
False-positive rate of D1 / D1-noise-aware as a function of Z is read from the correct-model cells (REG-L on a linear response, positive := |bias| ≤ 0.10 scale) of e7 (as registered) and e11.

**A1.3 — D4 (degree transport).** Fit REG-Q on the lowest-degree half of the units (degree ≤ median), predict the all-treated − all-control contrast of all units; assumption "the exposure response does not depend on degree".
Score = |τ̂_REG-L − τ̂_D4|; τ̂_D4 itself is reported as an estimator (`d4_est`). Evaluated on BA, thinned Stanford3, thinned ego-Facebook (grid e17), with and without degree-multiplicative effects (count, het_gamma = 0.5). Flag rule as D1.

**A1.4 — Grid e11 (H6′, GCR).** The e7 audit (D1, D1-Q, D2, D3, leverage, Z, plus A1.1/A1.2) under graph cluster randomisation: SBM n = 2000 with blocks as clusters (μ ∈ {0.5, 0.7, 0.85, 0.95}, d ∈ {10, 40}, p ∈ {0.25, 0.5}) and WS n = 2000 with Louvain clusters (resolution ∈ {1, 5, 15}, d ∈ {10, 40}, p = 0.5); the six e7 response families; R = 120. ρ is measured, not set. Same pre-registered rule, AUC, precision/recall as e7; Z uses d_eff.

**A1.5 — H7′ width law (no new run; computed on e7 and e11 replicates).** (i) oracle-M interval τ̂ ± (1.96·se_sandwich + B(M*)), with B(M) = M((1−p̂)²+p̂²)/2 and M* = the exact max |∂²/∂g² (γ(1−w2)H(g))| over g ∈ [0,1] of the cell's true 1-hop response (0 for linear, omitted 2-hop and count responses: the interval then has no bias term); (ii) c* = the smallest c such that τ̂ ± (1.96·se_sandwich + c) reaches coverage ≥ 0.9 in the cell; (iii) both against Z, n_eff and the prediction ∝ Z²σ_eff/√n_eff.

**A1.6 — Grid e13 (H8 θ×δ).** ER n = 2000, κ = 1 logistic threshold at θ ∈ {0.5, 0.7, 0.8, 0.9, 0.95} (steepness 12), p ∈ {0.1, 0.25, 0.5}, d ∈ {5, 10, 20, 40}, σ_idio = 0.5, plus convex and linear references; relaxed Hájek at δ ∈ {0, 0.1, 0.25, 0.5, 0.75}. Declared data-only rule for δ (Lepski type): δ̂ = the largest δ in the grid such that |τ̂(δ) − τ̂(δ′)| ≤ 1.96·sqrt(se(δ)² + se(δ′)²) for every smaller δ′ (se: linearised Hájek with the closed-2-hop dependence pattern); cells where the exposed class is empty for some δ are reported as such. Oracle-best δ = per cell argmin RMSE (reported as an upper bound for the rule).

**A1.7 — Grids e14, e15, e16.** e14: γ/β ∈ {0.25, 0.5, 1, 2, 4}, convex and threshold, ER / BA / SBM Bernoulli and SBM GCR (blocks); headline "fraction of the spillover recovered" = 1 − bias/(τ − β) next to DM. e15 (H1b): ER n = 5000, p = 0.5, d ∈ {10, 40}, σ_idio = 0, assignment-only redraw (300 draws), response y = z + 2√g (τ = 3) and linear-in-1-hop with omitted 2-hop term, frozen heterogeneity σ_α ∈ {0, 0.5, 1}, REG-L and REG-L2 (adds the 2-hop feature). e16 (H1c): ER, n ∈ {2000 … 10⁵}, d = round(√(r·n)) for d²/n = r ∈ {0.05, 0.2, 1, 4} (n ≥ 5·10⁴ only for r ≤ 0.2: memory), iid / HC2 / HC3 / sandwich / resampling; the sandwich is not run where n(d+1)² > 3·10⁷ and the cell says so.

**A1.5b — Grid e12 (n-dependence of the width law; added 2026-11-23 before its cells exist).** ER, Bernoulli, n ∈ {1000, 2000, 4000, 8000, 16000}, d ∈ {10, 40}, p ∈ {0.25, 0.5}, REG-L on a linear response (σ_idio ∈ {0.5, 1}: B is pure noise) and on a convex response (κ = 1, σ_idio ∈ {0.5, 1}); the full e7 diagnostic set plus A1.1/A1.2/A1.3; R = 80. The prediction tested: B ∝ Z²σ_eff/√n_eff on the linear cells.

---
# Amendment A2 (2026-11-23, committed before any B* column exists; requested by idea-repo#7, item H10)

Nothing registered earlier is changed. A2 adds an interval and a score that use the exact bias of the regression weights; they are computed from the assignments of the finished grids e7 and e11 by replaying their draws (`scripts/replay_bstar.py`; the replay is asserted to reproduce the raw table's τ, REG-L and p_obs).

**A2.1 — exact worst-case bias.** For REG-L, τ̂ = Σ w_i y_i with w = X (X′X)⁻¹ D (X = (1, z, g1), D = (0, 1, 1)). For a response whose 1-hop part is h(g1) with h″ integrable, bias = ∫₀¹ h″(t) K(t) dt, K(t) = Σ_i w_i (g_i − t)₊ − (1 − t)₊, so sup over |h″| ≤ M of |bias| = M·κ̄, κ̄ = ∫₀¹ |K(t)| dt (trapezoid on 201 points; `kint`). Intervals: **B\*(M̂)**: τ̂ ± (1.96·se_sandwich + M̂·κ̄) with M̂ = 2|c₂| + 4 se(c₂) as in D3 (taken from the raw table); **B\*(M\*)**: the same with the cell's true maximum curvature M* (as A1.5(i); 0 for linear, omitted 2-hop and count responses, so these have no bias term). Comparators: the constant-B interval (D3), the constant-B oracle-M interval (A1.5), and iid / sandwich. Reported per design (Bernoulli e7, GCR e11), in-class (linear, convex, concave) and out-of-class: mean coverage, share of cells below 0.90, mean width, width ratio to the iid interval.

**A2.2 — κ̄ as a design-only score.** κ̄ is a function of the graph and one assignment only. Score within mechanism: Spearman of the cell median of κ̄ (and of M*·κ̄) with |bias|/scale, with Z, and with the constant ((1−p)²+p²)/2 (the prior-M constant bound, H9); AUC against the positive label (|bias| > 0.10·scale), per grid.

**A2.3 — looseness.** |bias| / (M*·κ̄) per in-class cell with M* > 0: the median over cells and its range, per design. (|bias| ≤ M*·κ̄ is a theorem for the in-class response up to Monte Carlo error; a violation beyond 2 MC-SE would be reported as a bug.)

**Predictions fixed here (before the run).** (i) B\*(M\*) covers in-class cells at ≥ 0.9 and is tighter than the constant-B oracle interval by a factor that depends on p and Z (the idea-repo check gives κ̄ = .11–.27 against .25–.31 at n = 2000, d ∈ {10, 40}: at most about 2×). (ii) B\*(M̂) is dominated by M̂, whose 4·se(c₂) term is as large as the constant-B version's, so under GCR it is not close to the iid width; if it is not much tighter than the constant B there, that is reported as the result. (iii) κ̄ ranks cells within a mechanism mostly through p and Z.

**A2.4 — note on A2.3 (2026-11-23, after the replay, before the tables were read).** A2.3 says |bias| ≤ M*·κ̄ with κ̄ the cell median over replicates. The theorem is per replicate; for the replicate-mean bias reported in the summary tables the bound is M*·mean(κ̄). Under GCR the assignment-level p_obs varies widely across replicates (p_obs = 0 in 1.9 % of e11 replicates, where κ̄ = .5), so the median and the mean of κ̄ differ by up to 4× in some cells, and the registered median version showed 7 "violations" that are this artefact. `analyze_bstar.py` reports both; the mean version is the valid check of the theorem. The interval comparisons are per replicate and are unaffected; mean widths include the 1.9 % of degenerate e11 replicates, so the median-replicate width ratio is also given.

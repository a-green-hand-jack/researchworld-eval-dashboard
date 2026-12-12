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
# Addendum (2026-11-23): D4 degree transport and post-selection estimators (grid `e11`)

Written and committed before any `e11` cell was generated (no e11 cell exists at this commit). Brief rev. 4 asks for both; D1–D3 and the interval above are unchanged
and were evaluated as pre-registered (grid e7). Constants below are chosen a priori; nothing here is tuned on e11.

## D4 — transport of the exposure response from low-degree units
Applicability (data only): the graph has degree heterogeneity if q70(deg)/q30(deg) ≥ 1.5 and the low-degree set L = {i : deg_i ≤ q30(deg)} has ≥ 200 units; otherwise D4 is *undefined* (reported as not applicable, never imputed).
Fit REG-Q (1, z, g, g², z·g) by OLS on the units of L only (their g has sd ≈ √(p(1−p)/d_i), wider than the population's); apply the fitted β̂_L to the corner contrast of **all** units (assumption declared: the response shape h is the same across degrees):
τ̂_D4 = mean_i[Φ_i(all treated) − Φ_i(all control)] · β̂_L. Data-only bias estimate of the audited REG-L: b̂_D4 = τ̂_REG-L − τ̂_D4, score |b̂_D4|. τ̂_D4 is also reported as an estimator (`REG-D4`).
Expected from the declared assumption (a prediction, to be reported whether or not it holds): D4 tracks the REG-L bias on heterogeneous graphs when h is shared across degrees (linear, convex, threshold, het-direct), and fails where it is violated or the exposure is omitted (`count` = degree-multiplicative, het-indirect, 2hop-convex); on homogeneous ER it is undefined.

## Post-selection estimators (appendix; separate from the fixed-feature main analysis)
Library: 1, z, g, g², g³, z·g, z·g², g2 (2-hop exposure), standardised log-degree. Base model always contains (1, z, g).
* `REG-AIC`, `REG-BIC`: exhaustive search over the 2⁶ subsets of the six optional columns minimising n log(RSS/n) + 2k (AIC) or + k log n (BIC); corner prediction from the chosen OLS fit, using the same data for selection and fit.
* `REG-AIC-split`, `REG-BIC-split`: the same, with the selection made on a random half of the units and the OLS refitted on the other half (units are network-dependent; the split is not independent and is labelled so).
* `REG-LASSO`: LassoCV (5 folds, random units, standardised columns, unpenalised intercept) on the full library; corner prediction from the lasso coefficients.

## Grid e11 (fixed)
Graphs: ER (n=2000, d=20), BA (n=2000, d=20), Stanford3 thinned q=0.2, ego-Facebook thinned q=0.5. Mechanisms: linear, convex, threshold, 2hop-convex, count, het-direct, het-indirect (the e6 definitions, γ=1, σ_idio=0.5). p ∈ {0.25, 0.5}, Bernoulli. R=100.
Estimators: DM, REG-L, REG-Q, REG-G, REG-O, the five selection estimators, REG-D4; diagnostics D1 (REG-L), D3, D4 on every replicate; exact projection bias for REG-L/Q/G/O.
Evaluation: (i) cell-level Spearman between the median score (D4, D1, D3 bound B, leverage iid-se) and the measured |bias| of REG-L, within {heterogeneous graphs × shape-sharing mechanisms} and {heterogeneous graphs × violating mechanisms}, with bootstrap CIs over cells; (ii) RMSE, bias and sd of REG-D4 and of every selection estimator against REG-L/Q/O on the same draws, normalised by |β|+|γ|, with Monte-Carlo CIs; fraction of replicates in which each selection rule picks each term.

---
# Addendum 2 (2026-11-23): H8 θ×δ sweep, H9 sensitivity bound, D1 false-positive curve, γ/β sweep (grids `e12`–`e15`)

Written and committed before any cell of e12–e15 existed; requested in `experiment-repo`#6 (Brief rev. 5) and #7 (Outline rev. 6). D1–D4 and the interval of the first addendum are unchanged. Constants below are chosen a priori; nothing is tuned on e12–e15. Grids are defined in `netgate/grids.py` at this commit.

## A. H8: step location θ against the relaxed-exposure width δ (grid e12)
Response: κ=1, h = normalised logistic step (steepness 12) at θ ∈ {0.2, 0.35, 0.5, 0.65, 0.8}, γ=β=1, σ_idio=0.5; ER n=2000, d ∈ {5,10,20,40}, p ∈ {0.25, 0.5}; reference mechanisms linear and convex on the same (d, p); BA n=2000 d ∈ {10,20} × p × θ. R=200, Bernoulli.
Relaxed-exposure Hájek on the δ-grid Δ = {0, .05, .1, .15, .2, .25, .3, .4, .5, .6, .75, 1} (δ=0 exact exposure, δ=1 = difference in means with Hájek weights): treated units with g ≥ 1−δ, control units with g ≤ δ, inverse-probability weights from the unit's degree, self-normalised. Linearised iid standard error se_δ = sqrt(Σ v1²(y−m1)²/(Σv1)² + same for the control arm) (network dependence ignored; declared).
Data-driven δ (declared before reading):
* **Lepski(c=2)**: δ is eligible if ≥ 20 exposed units in each arm; among eligible δ in increasing order choose the largest δ_k with |est_k − est_j| ≤ 2·sqrt(se_j²+se_k²) for every eligible j<k. If no δ is eligible: δ=1.
* **plug-in MSE**: reference = smallest eligible δ; choose δ minimising se_δ² + max(0, (est_δ − est_ref)² − se_δ² − se_ref²).
* **oracle**: per cell, the δ ∈ Δ with the smallest RMSE (uses the truth; an upper bound, labelled).
* previous design-only rule (smallest δ with ≥ 50 expected exposed units per arm, n=2000) is also reported.
Evaluation: per cell RMSE, bias, sd of REG-L, REG-Q, REG-O, DM, Hájek(δ) for all δ, Hájek(Lepski), Hájek(plug-in), oracle; paired win/tie/loss of REG-L against each (paired bootstrap of the RMSE difference on the same draws, ties are ties). Geometry predictions, to be reported whether or not they hold: (i) relaxed Hájek(δ) is unbiased iff the step has settled on both exposed sets, i.e. θ + 0.18 ≤ 1−δ and θ − 0.18 ≥ δ (0.18 = half the 10–90% width of the steepness-12 logistic); (ii) REG-L loses to the oracle/data-driven Hájek only where the step lies inside the exposure bulk |θ − p| ≤ 2·sqrt(p(1−p)/d_hm). The 2×2 table of "measured loss/non-loss" against (ii), and of "Hájek biased/unbiased at the chosen δ" against (i), is reported; if REG-L is a loser outside the bulk, the geometric explanation is dropped (Outline C3).

## B. H9: sensitivity bound from the exact kernel (grid e13)
For the REG-L features Φ = (1, z, g), the bias of τ̂ for a response whose exposure part is r(g) = γ(H(g) − chord) with curvature c(u) = (γH)''(u) is, exactly in the design-averaged projection, bias = −∫₀¹ K(u) c(u) du, K(u) = D' M̄⁻¹ E[Φ_i G(g_i,u)], G(g,u) = min(g,u)(1 − max(g,u)), M̄ = E[Φ'Φ]/n, D the corner contrast of Φ. K is computed from the replicate's graph and p alone (20 design draws, 51-point u-grid), with no outcome. Define I = ∫|K|, I⁺ = ∫K⁺, I⁻ = ∫K⁻ (positive parts). Sharp bound under |c| ≤ M: |bias| ≤ B*(M) = M·I; if c ∈ [0,M] (convex class): bias ∈ [−M I⁺, +M I⁻]; if c ∈ [−M,0]: bias ∈ [−M I⁻, +M I⁺]. Taylor bound of the first addendum: B(M) = M((1−p̂)² + p̂²)/2. The ratio I / (((1−p)²+p²)/2) is design-only and is reported by (p, d, family). Checks: (a) −∫K c equals the Monte-Carlo exact projection bias of REG-L (theory) in cells with w2=0, homogeneous γ; (b) B*(M_true) ≥ |measured bias| where M_true = sup|c| of the cell (inside the class).
Rules for M (fixed now): **A (declared)**: M_A = 2·max(|b̂_g|, 0.05·sd(y)), with b̂_g the REG-L coefficient on g, i.e. "curvature of the exposure response at most twice its fitted slope (the curvature of γg²)". **B (estimated)**: M_B = 2|ĉ₂| + 4·se₂ with ĉ₂, se₂ from D3 (REG-Q, network-sandwich se). Sweep (coverage vs M): M = m·|b̂_g|, m ∈ {0.5, 1, 2, 4, 8} (m=2 is rule A).
Intervals (all for τ): τ̂ ± (1.96·se + B*(M)) with se ∈ {network sandwich (primary), iid}; M ∈ {A (primary), B}; signed variant: sign of ĉ₂ if |ĉ₂|/se₂ > 2 else two-sided; Taylor comparator τ̂ ± (1.96·se + B(M)) with the same M and se.
Breakdown curvature (se = sandwich): M*₀ = max(0, |τ̂| − 1.96se)/I (curvature that makes the interval contain 0), M*_DM = max(0, |τ̂ − DM| − 1.96se)/I (curvature that explains away the difference from DM).
Evaluation grid e13: ER, SBM(μ=0.7), BA, WS n=2000, d ∈ {5,10,20,40}, p ∈ {0.1,0.25,0.5,0.75}; Stanford3 (q=0.2) and ego-Facebook (q=0.5) × the same p; σ_idio=0.5, γ=β=1; 11 mechanisms; R=40 per cell. **Inside the class (homogeneous γ, single hop, curvature bounded)**: linear, convex (κ=1), convex-half (κ=0.5), concave, het-direct. **Violating**: threshold (θ=0.5, |c| up to ≈14 > M_A), contagion (θ=0.3), 2hop-linear, 2hop-convex, count, het-indirect. Reported: coverage of each interval pooled by class with Wilson CIs, by Z-bin (Z0+Z1 terciles) and by regime (|bias| ≤ 0.5 sd / > 2 sd), width by Z, ratio of B*(M_A) to the Taylor bound and to the measured |bias|, M*₀ and M*_DM by graph family and Z. Failure rule: inside the class a coverage below 0.90 is reported as a failure of the bound (not of the class).

## C. Correct-model false-positive curve of D1 and a noise-aware D1 (grid e14)
Cells: REG-L is the correct model (linear response, bias = 0), σ_idio ∈ {0.5, 1.0}, ER/SBM(μ=0.7)/BA/WS n=2000, d ∈ {5,10,20,40,80}, p ∈ {0.1,0.25,0.5,0.75}; R=80. D1 as in the first addendum (flag iff D1 > 0.10·max(|τ̂|, sd(y))). **Noise-aware D1**: z = |e0 − e1| / sqrt(se_e1² + se_e0²), se_e1 = (1−p̂)/gap_up · sd(residual in the tail)/√n_tail (iid; same for the lower tail); noise-aware flag = D1 flag AND z > 2. Reported: false-positive rate (flag rate when bias = 0) of both flags by Z0+Z1 bin and by p, with Wilson CIs, and their true-positive rate on the e7 cells (same flags recomputed from e7 replicates where d1 columns exist).

## D. γ/β sweep and the spillover-recovered scale (grid e15)
ER n=2000, β=1, γ ∈ {0.25, 0.5, 1, 2, 4}, shape ∈ {convex, thresh}, κ=1, p ∈ {0.25, 0.5}, d ∈ {5, 20, 50}, σ_idio=0.5; R=100; REG-L, REG-Q, REG-O, DM. Fraction of spillover recovered = 1 − bias/γ and RMSE/γ (indirect effect γ; τ = β+γ).

## E. n-dependence at fixed harmonic-mean degree (grid e16)
ER, SBM(μ=0.7), BA, WS, d ∈ {10, 40}, n ∈ {1000, 2000, 4000, 8000, 16000}, p=0.5, mechanisms linear, convex, threshold; R=60. Reported: bias and sd of REG-L against n, exact projection bias, sd/√(σ²L/n); collapse residual against n.

---
# Addendum 3 (2026-11-23): H4 observed-graph error map (grid `e17`), fixed before any e17 cell exists
ER and BA, n=2000, d=20, p=0.5, Bernoulli; observed graph = true graph with a fraction q ∈ {0, .05, .1, .25, .5} of its edges replaced by uniformly random non-edges (edge count preserved; isolated nodes get one random edge); interference range w2 ∈ {0, .25, .5} (weight of the 2-hop exposure in the true response); response linear or convex (κ=1), γ=β=1, σ_idio=0.5; R=100. All feature maps (REG-L, REG-Q, REG-G, REG-O) are built from the *observed* graph, the outcomes from the true one; DM is unaffected. Reported: bias, sd, RMSE of each estimator against q (bias-squared share), exact projection bias with observed-graph features (Monte Carlo over the design), and the ratio of measured to predicted bias. Prior stated before running (Brief H4): degradation is graceful in q for 1-hop responses and is *not* graceful when the 2-hop exposure carries weight, because the omitted exposure sits at the corner; q=0, w2>0 is the omitted-2-hop case already measured in e7. Failure reading: if REG-L's RMSE rises by less than 25% from q=0 to q=0.25 at w2=0, the 1-hop part is called graceful.

---
# Addendum 4 (2026-11-23): H9 bulk/tail split with M_in and M_out (grid `e13b`), and C1 under fixed-size assignment (grid `e18`), fixed before any e13b/e18 cell exists

Requested in `experiment-repo`#8 (Outline rev. 7). Nothing in addenda 1–3 changes. Constants are chosen a priori.

## A. H9: M_in estimated, M_out assumed (grid e13b)
`e13b` replays the draws of `e13` exactly (`seed_cfg` = the e13 cell; the e13 columns reproduce those of a completed e13 cell, checked before use) and adds columns computed from the replicate's own graph and assignment.
* **Realised exposure cloud**: [a, b] = [q₀.₀₁, q₀.₉₉] of the replicate's realised exposures g₁ᵢ (all units). Bulk = [a, b]; tail = [0, a) ∪ (b, 1]. I_in = ∫_{bulk}|K|, I_out = ∫_{tail}|K| (K on the replicate's graph and p, as in addendum 2).
* **M_in** (estimated from data that lie in the bulk): rule B of addendum 2, M_B = 2|ĉ₂| + 4·se₂ (D3, REG-Q, network sandwich); rule A (declared, 2·max(|b̂_g|, 0.05 sd(y))) is carried alongside. **M_out = ρ·M_in is assumed**, ρ ∈ {0, 1, 2, 4, 8, 16}; nothing in the data speaks to it.
* Interval: τ̂ ± (1.96·se_sandwich + M_in·(I_in + ρ·I_out)). **Breakdown ratio** ρ*₀ = (|τ̂| − 1.96 se − M_in I_in)/(M_in I_out): the smallest M_out/M_in at which the interval contains 0 (ρ*_DM: contains the difference-in-means estimate, same formula with |τ̂ − DM|). ρ* < 0 means the bulk part alone already reaches 0 (reported as such, not clipped).
* Truth, for checking only: c_in = sup_{u∈bulk}|c(u)|, c_out = sup_{u∈tail}|c(u)| (fine grid, 2001 points) and the realised ratio c_out/M_in.
* Reported: coverage (Wilson) vs ρ pooled by class (inside / violating) and by whether c_out/M_in ≤ ρ ("assumption true"), the distribution of ρ*₀ and ρ*_DM by graph family and Z-tercile, the per-replicate K(u) (51 points; results/tidy gets the cell mean), I, I⁺, I⁻, I_in, I_out per cell with Z₀, Z₁ (exact p and d_hm) so the regime boundary |B*(M)| = sd can be drawn in the (Z₀, Z₁) plane. Failure rule as in addendum 2: inside the class, with ρ equal to the true c_out/M_in rounded up on the ρ grid, coverage below 0.90 is a failure of the bound.

## B. C1 under assignment mechanism (grid e18)
ER n=2000, d ∈ {5, 20, 50}, p ∈ {0.25, 0.5}; responses: linear σ_idio=0.5; linear σ_idio=0, σ_α=0.5; convex κ=1 σ_idio=0.5; convex σ_idio=0, σ_α=0.5; threshold σ_idio=0, σ_α=0.5; REG-L; Bernoulli(p) against complete randomisation with exactly round(pn) treated; R=300, same cell otherwise (graph, parameters; each design arm has its own seeds). Reported per cell: bias, sd, sd/√(σ²L/n), network-sandwich and iid SE and their coverage, sd(p̂) under Bernoulli and the share of Var(τ̂) explained by p̂ (regression of τ̂ on p̂ across replicates), sd ratio Bernoulli/fixed. Prior stated before running: in cells with σ_idio=0 and a smooth response the Bernoulli sd is dominated by p̂, the fixed-size sd is smaller by a large factor, and the bias is identical in the two arms; with σ_idio>0 the two sds agree within 10%. The claim "the SE is √(σ²L/n) in cells with σ_idio>0" is scoped to Bernoulli unless the fixed-size arm agrees.

## Addendum 4, B′ (2026-11-23, written after reading the first 41 of the 60 e18 cells)
Reading of the partial e18 (σ_idio ∈ {0, 0.5} with σ_α = 0.5 where σ_idio=0): the Bernoulli/fixed-size sd ratio is within 0.88–1.10 in every cell and the registered prior of B ("with σ_idio = 0 and a smooth response the Bernoulli sd is dominated by p̂, the fixed-size sd is smaller by a large factor") is **not** supported there (REG-L adjusts for z and g, which absorbs most of p̂; R² of τ̂ on p̂ ≤ 0.23). The reviewer's case is a response with *no* frozen heterogeneity or noise, so e18 gets 24 more cells, `kappa=1` convex and threshold, σ_idio = σ_α = 0, same d × p × design, R=300: the only variance is the assignment's. The partial-read result of the 60 stays in the report whatever these 24 show.

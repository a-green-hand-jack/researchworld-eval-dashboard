# Findings so far (analysis role; interim, grid e6 still running — see STATUS.md)

All numbers are from `results/summary/*.csv` (reproduce: `scripts/run_grid.py <grid>`, `scripts/summarize.py <grid>`).
Simulation family: Y_i(z) = alpha_i + beta z_i + gamma[(1-w2) H(g1_i) + w2 H(g2_i)], beta = gamma = 1 (GATE = 2 regardless of curvature),
H = (1-kappa) g + kappa h(g), n ≈ 2000 unless stated, R replicates per cell. Everything is evidence for this stated family, not a theorem.

## F1 — leverage predicts the variance when the model is right (grids e1b, e1) → C1 supported in the iid slice; the network sandwich is not a usable interval at high d/n
REG-L / REG-O on a linear response, sigma_idio = 1, ER/SBM/BA/WS, d in {5,10,20,40}, p in {0.2,0.5}, R = 300:
sd(tau_hat) / sqrt(sigma^2 L / n) lies in [0.94, 1.09] in all 32 cells (L = corner leverage averaged over replicate graphs).
The iid OLS interval covers 0.91–0.97; the pre-registered network sandwich (closed 2-hop dependence pattern) **under-covers as d grows even though
the model is exactly right**: coverage 0.55 (ER, d=40, p=0.5), 0.58 (BA), 0.63 (SBM), 0.79 (WS) at n = 2000; its SE is 0.68–0.9× the true sd.
The count-feature variant REG-Lc, applied to a fraction-exposure response, is biased (coverage 0–0.9; ER d=5, p=0.5 coverage 0.00).

**F1b — scaling in n, d, p, sigma (grid e1: ER, REG-L, linear response, correct model, n ∈ {500…8000}, d ∈ {5…80}, p ∈ {0.1, 0.3, 0.5}, sigma ∈ {0.5, 1}, R = 400, 150 cells).**
sd(tau_hat)/sqrt(sigma^2 L/n) has median 1.01 and range 0.90–1.15 over all 150 cells (no trend in n, d, p or sigma; Monte-Carlo noise of an sd at R = 400 is ≈ 3.5%, and the extremes lie at n = 500 and d = 80). The iid OLS interval covers 0.92–0.97 in all 144 cells where it is computed (median 0.95); REG-L's mean bias is 0.0005 in units of the outcome scale.
The pre-registered sandwich is worse the larger d²/n: SE/true-sd median 0.98 for d²/n < 0.05, 0.85 for d²/n ≈ 0.2–0.5, 0.66 for 0.5–1.9, 0.24 for d²/n > 1.9; coverage falls from 0.94 (d = 5) to 0.83 (d = 20), 0.60 (d = 40) and 0.23 (d = 80, median; min 0.005 at n = 500, d = 80).
At n = 8000 it recovers (median coverage 0.93) except d = 80, where the sandwich was **not run** (memory guard n(d+1)² ≤ 3·10⁷; 6 cells, marked NaN, not imputed). The iid SE is the right one here because the model is correct and errors are independent; the sandwich's failure is a many-dependent-pairs (small-sample) effect, and e9/e10 test the alternatives.
Condition: this is the correctly specified, homoskedastic slice; it says nothing about leverage when the model is wrong (that is C2/C4).

## F2 — the bias floor equals the exact projection bias and does not shrink with n (grid e2b) → C2 supported
ER, d = 20, p = 0.25, kappa = 1, n from 250 to 8000, R = 200: measured REG-L bias vs exact projection bias (design-only Monte Carlo,
independent seeds): convex −0.47 vs −0.473 at every n (MC SE 0.004–0.03); threshold −0.14…−0.18 vs −0.145…−0.149. sd falls as n^-1/2
(0.37 → 0.058 at sigma_idio = 0 with frozen heterogeneity), so for n ≥ 1000 the error is bias-dominated.
Flexibility does not fix this: REG-Q has 3.7× the sd of REG-L at n = 8000, and for the threshold response its bias is **+1.5** (REG-L: −0.15) — it
extrapolates the wrong way; REG-O (true shape known) is unbiased with ≈1.8× the sd of REG-L (leverage of g^2 feature).

**F2b — bias prediction across the knob grid (grid e2: ER, n = 2000, kappa ∈ {0, .25, .5, 1} × shape {convex, concave, thresh} × p ∈ {.1, .25, .5, .75} × d ∈ {5, 10, 20, 50} × sigma ∈ {0, .5}, 320 cells, R = 200).**
Exact projection bias (computed from the graph and design with its own seeds, independent of the replicates) vs the measured bias of REG-L: correlation 0.9996 over the 320 cells; median |measured − predicted| = 0.006, max 0.033;
z = (measured − predicted)/√(se_meas² + se_pred²): 3.4% of cells have |z| > 2 and none |z| > 3 (nominal 5%, 0.3%) — no sign of a systematic gap.
The same prediction holds for the other fixed-feature regressions up to their larger Monte-Carlo noise (REG-Q correlation 0.977, REG-G 0.987; the largest REG-Q discrepancies are the d = 50, p = 0.1 cells where its sd is ≈ 3.7 and the bias se 0.26, |z| < 3). REG-O (true form) has no bias: median |bias| < 0.01, max 0.18 at the same high-variance corner.
Size and where it lives: |bias| grows with kappa (median 0.11, 0.23, 0.46 at kappa = .25, .5, 1 for convex/concave; thresh 0.08, 0.17, 0.33), with d (median 0.08 at d = 5, 0.22 at d = 50) and with the asymmetry of p: it is ≈ 0 at p = 0.5 for the symmetric convex/concave shapes
(median 0.007) and 0.34 at p = 0.1. **The bias floor is therefore a function of p and shape, not just of kappa**; the thresh shape at p = 0.5 is not symmetric and keeps a bias of ≈ 1.0 at kappa = 1 (see F3).
Consequences for error: for kappa > 0 the squared bias is a median 67% of REG-L's MSE; REG-L beats DM in 98.6% of kappa > 0 cells (DM RMSE ≈ 1.00, bias −gamma), beats REG-Q in 74%, REG-G (fixed features) in 100%; REG-O (oracle form) beats REG-L in 95% — a bound, not a competitor.
Over all 320 cells REG-Q beats REG-L in 75 (median RMSE ratio 1.68; 4–14 at d = 50, p = 0.1, mean 8.2), i.e. extra flexibility without the right form costs variance faster than it removes bias.
Coverage under misspecification: iid interval covers 0.70 (median) and 0.56 (mean) for kappa > 0, down to 0.00; the sandwich 0.44 (median) — neither accounts for bias (this is what H7 / the bias-aware interval in e7 addresses).

## F3 — regression vs HT/Hájek vs DM (grid e3; Bernoulli, n ≈ 2000, sigma = 0.5, d from 2 to 50) → **the outlined crossover (C3/H8) is NOT supported as stated**
Exact design-based RMSE of full-exposure HT (exact variance from the pair formula; validated against 2·10^5 Monte Carlo draws: var 1.185 vs 1.188):
0.28 (d=2, p=.5) → 0.97 (d=5) → 12 (d=10) → 1.8·10^3 (d=20) → 2.6·10^9 (d=50), i.e. exponential in d. REG-L: 0.04–0.16 over the same range in linear cells.
REG-L beats exact HT at every d ≥ 2 in all 10 (mechanism, p) cells (100 (cell,d) pairs); the crossover with unbiased HT sits at d ≈ 1–2.
Against the practical Hájek form (arm-mean fallback when nothing is exposed; it degenerates into DM, RMSE → 1.0, for d ≳ 15–20) REG-L is better in 86 of 100 (cell,d) pairs.
The 14 where Hájek is better (REG-L bias-dominated; differences ≤ 0.03 for convex kappa=1 p=0.2 at d=3–5) are mostly the threshold kappa = 1, p = 0.5 cell, for every d:
REG-L RMSE 0.09 (d=2), 0.38 (d=5), 0.83 (d=10), 1.24 (d=20), 1.61 (d=50) vs Hájek 0.07, 0.19, 0.49, 0.98, 1.00.
A *relaxed* exposure Hájek (delta = 0.25, biased by construction) is far better than REG-L in that cell (0.05 vs 0.17 at d=3; 0.24 vs 1.24 at d=20): the real
competitor in the bias-dominated regime is relaxed exposure, not exact HT. DM RMSE ≈ 1.0 (bias = −γ) in every cell; REG-L beats DM in 96 of 100 pairs and is **worse than DM**
only in thresh kappa = 1, p = 0.5 for d ≥ 15 (1.08–1.61 vs 1.00). REG-Q at p = 0.2 blows up with d (1.5 at d=50 on a linear response vs REG-L 0.19).

## F4 — staggered rollout at matched measurements (grid e8; ER n=2000, d in {10,40}, T+1 = 3, 5, 9 measurements) → C7 partly
Repeating T+1 independent Bernoulli(0.5) experiments and pooling the regression lowers sd (0.071 → 0.026 at d=10) but leaves the bias unchanged
(threshold: +0.83 at every T; 2-hop convex: −0.50). Staggered rollout (corner observed, no-carry-over assumed): STAG-direct is unbiased with sd 0.015 (noise only);
the pooled linear regression on rollout data is nearly unbiased but its bias *grows* with T (threshold d=10: 0.04, 0.13, 0.19 for T = 2, 4, 8)
because interior stages dominate the fit. The corner has to be in the data, not only more data; STAG buys this with its stated extra assumptions.

## F3b — paired win/tie/loss of REG-L against each competitor on the same draws (e3 + e3c; `results/summary/c3_pairs.csv`, `scripts/analyze_c3.py`)
100 (mechanism, p, d) pairs; per pair, paired bootstrap (400 draws over the 300 replicates) 95% CI of RMSE(REG-L) − RMSE(competitor): win = CI < 0, loss = CI > 0, tie otherwise.
Relaxed-exposure Hájek at δ ∈ {0 (exact), 0.1, 0.25, 0.5, 0.75}; "declared δ" = smallest δ on the grid with ≥ 50 expected exposed units per arm (n, d, p only); "oracle δ" = best δ in that cell (uses truth, an upper bound for the family).

| competitor | REG-L wins | ties | REG-L loses |
|---|---|---|---|
| DM | 96 | 0 | 4 |
| Hájek δ=0 / 0.1 / 0.25 / 0.5 / 0.75 | 83 / 82 / 79 / 93 / 96 | 6 / 6 / 5 / 1 / 0 | 11 / 12 / 16 / 6 / 4 |
| Hájek, declared δ | 84 | 3 | 13 |
| Hájek, oracle δ | 77 | 6 | 17 |
| REG-Q | 55 | 27 | 18 |
| REG-O (true shape, not a competitor; upper bound) | 0 | 34 | 66 |

Every loss to the declared-δ Hájek is in the threshold shape at p = 0.5 (kappa = 1: losses at all 10 d; kappa = 0.5: losses at d = 5, 7, 10, ties at d = 3, 4, 50). Against the oracle δ also 4 convex kappa = 1, p = 0.2 cells (d = 2–5, 1 loss + 3 ties). REG-L loses to DM only in
threshold kappa = 1, p = 0.5 for d ≥ 15. Reading: the contest is line (regression) vs step (relaxed exposure): regression wins unless the response is step-like and the step sits at the centre of the exposure distribution. Exact HT (δ=0 with no fallback) is exponentially variance-limited (F3).

## F5 — design-only variance: every standard error is about right; coverage fails through bias, not through the SE (grid e10: graph, heterogeneity and noise frozen per cell, only the assignment redrawn; REG-L; 128 cells = 4 graph families × d ∈ {5, 10, 20, 40} × p ∈ {.2, .5} × 4 responses, R = 500)
Ratio of the mean estimated SE to the design sd of tau_hat (median [5%, 95%] over the 128 cells): iid-OLS 0.98 [0.87, 1.06], HC3 0.99 [0.89, 1.06], cluster-robust 0.99 [0.89, 1.05], assignment resampling ("rerand") 0.98 [0.89, 1.04], **pre-registered network sandwich 0.95 [0.74, 1.03]**.
The sandwich is the only one with a visible deficit, concentrated at d = 40 (median ratio 0.78, range 0.70–0.91, all four families); at d ≤ 10 it is 0.98–1.00. (The design sd itself has ≈ 3% Monte-Carlo error at R = 500.)
So when the heterogeneity is frozen, the iid-residual variance is not far from the true design variance in this family (it does not show the 2–9× gap that motivated the cell design); the e1 result (sandwich failure at large d²/n) reappears as d = 40 at n = 2000.
Coverage is governed by bias: responses where REG-L is misspecified (convex/thresh kappa = 1; linear in the 2-hop exposure with w2 = 0.5, where REG-L's 1-hop feature omits half the effect: bias ≈ 0.5) cover 0.50 / 0.06 / 0.00 (median over cells) with every SE, while the correctly specified linear response covers 0.95 (iid, HC2, HC3, resampling) and 0.92 (sandwich, CRVE).
Restricting to the 50 cells whose measured |bias| < 0.5 sd (a post-hoc selection, so indicative only) all eight intervals cover 0.89–0.95. Conclusion for the interval claim (C6): no choice of the variance estimator repairs coverage; only a bias term (H7) or a different estimand can. Condition: Bernoulli design, n = 2000, REG-L only.

## F6 — GCR cluster scale (grid e5: n = 2000, d = 20; SBM mu = 0.8 / 0.5, WS rewire 0.05, ER; Louvain resolution 0.7–50 at p = 0.5, Bernoulli reference; 4 responses; R = 150; 112 cells) → C7 partly: a gain where communities exist, no gain without; the U is mostly one arm
RMSE of REG-L under graph cluster randomisation, best resolution on the grid vs Bernoulli(0.5) (resolution 0.7 on ER is one giant cluster, rho = 1, no contrast: excluded from the minimum; it gives RMSE ≈ 1.4–1.5 in every ER cell).
"rho" = fraction of edges inside a cluster at the best resolution. "DM best" = difference in means at its own best resolution (both oracle choices of the resolution, so an optimistic comparison for both).

| response | graph | Bernoulli | best res (rho) | GCR best | ratio | res 50 | DM best |
|---|---|---|---|---|---|---|---|
| linear | ER / SBM .5 / SBM .8 / WS | .107 / .089 / .091 / .107 | 2 (.19) / 1 (.50) / 2 (.79) / 0.7 (.91) | .086 / .062 / .045 / .025 | .80 / .70 / .49 / .23 | .099 / .088 / .093 / .035 | .76 / .56 / .23 / .10 |
| convex kappa=1 | same | .095 / .105 / .098 / .097 | 50 (.07) / 15 (.13) / 5 (.79) / 1 (.91) | .093 / .097 / .082 / .032 | .98 / .93 / .83 / .33 | .093 / .098 / .097 / .055 | .77 / .57 / .23 / .10 |
| linear in 2-hop exposure, w2 = .5 | same | .505 / .508 / .499 / .239 | 2 (.18) / 2 (.49) / 1 (.79) / 0.7 (.91) | .432 / .319 / .148 / .047 | .85 / .63 / .30 / .20 | .481 / .470 / .433 / .106 | .82 / .69 / .32 / .13 |
| threshold kappa=1 | same | 1.22 / 1.22 / 1.21 / 1.27 | 1 (.39) / 0.7 (.54) / 2 (.79) / 0.7 (.91) | .612 / .306 / .050 / .036 | .50 / .25 / .04 / .03 | 1.23 / 1.17 / 1.11 / .099 | .62 / .28 / .035 / .034 |

Reading. (i) Without communities (ER) GCR buys little for the smooth responses (ratio 0.80–0.98) and the best cluster scale is where clusters are small; with communities and clusters near them (rho ≥ 0.79) it cuts RMSE by 1.2–4× and removes most of the threshold bias (1.2 → 0.05 on SBM mu=.8; consistent with exposure mass moving to the corners, where the step sits; exposure distributions were not inspected here).
(ii) The U-curve is mostly its right arm: coarsening past the community scale (SBM mu = .8: res ≥ 15, rho 0.19) restores the Bernoulli RMSE (threshold 0.09 → 0.93 → 1.11 from res 5 → 15 → 50), with rho falling from 0.79 to 0.19. The left arm (too few clusters) shows as larger sd at res 0.7–1 on the graphs whose Louvain partition is coarse (ER 0.7: degenerate; SBM mu=.5 0.7: sd 0.34 vs 0.06–0.09 at res 1–2); on graphs with community structure it is flat or small. The best resolution lies strictly inside the grid in 11 of 16 (graph, response) pairs and at the 0.7 end in 4 (WS: rho > 0.9 already), at 50 in 1.
(iii) Where the cluster scale is right, DM catches up with REG-L only on the threshold response (SBM mu=.8: 0.035 vs 0.050; WS 0.034 vs 0.036) and loses by ≈ 2–9× elsewhere in the smooth responses; REG-L is the better estimator under GCR for linear, convex and 2-hop responses on every graph (ER 2-hop: 0.43 vs 0.82; SBM .8 2-hop: 0.15 vs 0.32).
(iv) The 2-hop response keeps a bias of −0.42 (ER, res 2) to −0.12 (SBM .8, res 1) because REG-L's 1-hop feature omits half the effect, independent of the cluster scale until clusters hold the 2-hop ball.
Conditions: p = 0.5, one n and d, Louvain resolution as the scale knob (cluster count and rho depend on the graph, so the same resolution is not the same scale across graphs; rho is the comparable axis). Single-run cell RMSEs have 95% bootstrap CIs of ±0.01–0.3 (largest where a few runs hit near-degenerate cluster counts); differences below ≈ 20% between neighbouring resolutions are not resolved. Hájek-relaxed under GCR is not in this grid (it needs the exposure-mapping of the cluster design); stated as not run.

## F7 — the collapse (grid e4; REG-L; Bernoulli p ∈ {.1, .25, .5}; ER, SBM, BA, WS at n = 2000 and d ∈ {5, 10, 20, 40, 80}; Stanford3 (n up to 11 586) and ego-Facebook thinned to q ∈ {.05…1} / {.1…1}; 3 responses; R = 200; 261 cells, 87 per response; `scripts/analyze_c4.py`) → C4 holds with the harmonic-mean degree; the mean degree fails on degree-heterogeneous graphs; one of (Z0, Z1) is not enough
Z0 = p/s, Z1 = (1−p)/s with s² = p(1−p)/d for a degree summary d.
(A) Variance, no fitted parameter: sd(tau_hat)·√n/σ_tot against Z0 + Z1 = 1/s on the correctly specified linear response (29 graph settings × 3 p = 87 cells). With d = harmonic mean degree: R² of the identity line 0.97, rank agreement (Spearman) 0.99, median |log ratio| 5.7% (mean log ratio +0.06; the Monte-Carlo error of an sd at R = 200 is ≈ 5%). By family R² is 0.82 (ego-Facebook), 0.85 (Stanford3), 0.98–0.99 (ER, SBM, BA, WS). With the **mean** degree the same identity gives R² 0.61 overall and −5.9 on Stanford3 (observed sd is 0.54× the prediction, since the mean degree overstates the exposure variance), −1.3 on ego-Facebook, but 0.97–0.995 on ER, SBM, WS, BA (BA with mean degree 0.965, harmonic 0.975): the mean degree is only wrong where the degree distribution is heavy-tailed or the graph has very-low-degree nodes. The harmonic mean is the right summary because the pooled exposure variance is p(1−p)·mean(1/d_i).
(B) Bias, leave-one-family-out (cubic polynomial of (log Z1, log Z0) fitted on five families, predicted for the sixth; bias normalised by the outcome scale; threshold response kappa = .5 and concave kappa = 1 with sigma_alpha = .5; the linear response has no bias): held-out R² 0.967 (threshold) and 0.897 (concave) with harmonic Z, 0.770 and 0.750 with mean-degree Z; the worst held-out family is Stanford3 (prediction RMSE 0.056 and 0.080 against sd 0.175 and 0.139 of the normalised bias). Rank agreement 0.98 and 0.90.
Two honest qualifications. (1) Z adds nothing over its inputs: a polynomial in (log d_hm, p) predicts as well (R² 0.966 / 0.897) because (Z0, Z1) is a re-parametrisation of (d, p); the claim carried is "the degree summary that works is the harmonic mean, and the error is a function of two numbers (d_hm, p)", not that Z is a new variable. (2) One coordinate is not enough: Z1 alone (R² 0.27 thresh, 0.62 concave) or Z0 alone (0.48, 0.04) fails across p; the collapse is in the pair, or in Z0 + Z1 for the variance only.
Not tested here: dependence on n (fixed ≈ 2000, except the real graphs), Bernoulli design only (GCR via d_eff is in e5, F6), REG-L only, one threshold and one concave response. Stanford3 at q = 1 has no sandwich SE (memory guard; 9 cells = 3 responses × 3 p).

## F8 — standard errors as n grows (grid e9; REG-L; ER, SBM, BA; n ∈ {2000, 4000, 8000, 16000}; d ∈ {10, 40}; p = 0.5; linear (exact model) and convex kappa = 1 response; fresh graph, noise and assignment every replicate; R = 100; 48 cells) → the iid / HC interval is as good as any; the pre-registered network sandwich needs many independent 2-hop balls
Coverage of nominal 95% intervals (mean over the 3 graph families; each cell has R = 100, so a cell's Wilson half-width is ≈ 0.04 and a mean over 3 families ≈ 0.025):
| response, d | n | iid / HC2 / HC3 | network sandwich (pre-registered; HC variants identical) | cluster-robust | assignment resampling |
|---|---|---|---|---|---|
| linear, 10 | 2000 / 4000 / 8000 / 16000 | .93 / .93 / .97 / .96 | .90 / .92 / .97 / .96 | .92 / .88 / .93 / .94 | .93 / .93 / .96 / .96 |
| linear, 40 | 2000 / 4000 / 8000 / 16000 | .95 / .97 / .95 / .95 | **.63 / .76 / .81 / .87** | .93 / .94 / .89 / .91 | .95 / .96 / .96 / .95 |
| convex, 10 | 2000 / 4000 / 8000 / 16000 | .92 / .94 / .93 / .92 | .90 / .94 / .94 / .95 | .88 / .91 / .88 / .90 | .91 / .94 / .93 / .92 |
| convex, 40 | 2000 / 4000 / 8000 / 16000 | .96 / .94 / .96 / .93 | **.60 / .77 / .86 / .85** | .93 / .92 / .93 / .88 | .97 / .94 / .96 / .93 |
Over all 48 cells the mean coverage is 0.94 (iid), 0.95 (HC2, HC3), 0.94 (resampling), 0.91 (cluster-robust) and 0.85 (sandwich; range 0.55–0.99); the sandwich's SE is 0.76–0.78 of the true sd at (n = 2000, d = 40) and 0.90–0.97 at n ≥ 4000, d = 40.
Reading. The sandwich converges as the number of independent 2-hop balls n/|ball2| grows (median 1.7, 2.8, 5.0, 9.4 at d = 40 and n = 2000…16000; 17–132 at d = 10): it is right at d = 10 from the start and still 0.85–0.87 at n = 16000, d = 40 (about 9 independent units). Cluster-robust errors (Louvain clusters) are slightly liberal (0.88–0.94) everywhere. In this family nothing dependence-aware is better than iid-OLS or HC; the dependence-aware interval is the one that fails where it is most needed (large d²/n). Together with F1b and F5 this settles C1's variance half: the leverage standard error is right, and the network sandwich is not a safe default at the effective-sample sizes reached here.
Condition: the convex response at p = 0.5 leaves REG-L with almost no bias in this family (|bias| ≤ 0.01 in the Bernoulli cells of e5), so coverage here tests the SE only; bias-driven failure is F5/e7. The idiosyncratic noise is independent across units, so residual dependence arises only from misspecification (and, in F5, from frozen heterogeneity); a design with strong shared noise across neighbours is not in this grid.

## F9 — the pre-registered diagnostic and bias-aware interval (grid e7; REG-L audited; 480 cells = ER/SBM/BA/WS × d ∈ {5, 10, 20, 40, 80} × p ∈ {.1, .25, .5, .75} × 6 response mechanisms/noise settings; n = 2000; R = 120 → 57 600 replicates; thresholds and definitions as fixed in PREREG.md; `scripts/analyze_c6.py`) → **negative for the diagnostic as a general-purpose bias detector, positive but over-wide for the interval**
Cells: 480 (80 per mechanism: linear (no bias), convex κ=1, concave κ=1, convex linear-in-2-hop mixture w2 = .5, threshold, count); 336 have |bias| > 2 MC-SE ("resolved"), 277 of them have |bias| > 0.10·(|β|+|γ|) = 0.2 ("positive": base rate 0.82 among resolved cells). Every figure below is over those cells unless stated; the all-cells rank correlations use 480.

**Does the score rank cells by |bias|? (cell level, Spearman of the median score over replicates against the measured |bias|; csv `c6_rank.csv`)**
| score | all 480 cells | concave | convex | 2-hop | count | threshold |
|---|---|---|---|---|---|---|
| D1 extrapolation (REG-L) | .11 | .61 | .60 | .32 | .34 | **−.73** |
| D1 (REG-Q audited) | .19 | .75 | .75 | .42 | .39 | .61 |
| D2 family spread | .24 | .78 | .80 | .21 (p = .06) | .06 (p = .60) | .00 |
| D3 curvature bound B | .16 | .78 | .78 | .22 (p = .05) | −.02 | .14 (p = .23) |
| baseline (a) leverage iid-SE | .03 | .58 | .61 | .17 | −.31 | .51 |
| baseline (b) corner distance Z | .30 | .63 | .62 | .66 | −.27 | .49 |
Replicate level (score vs |τ̂ − τ|): pooled Spearman 0.05 (D1), 0.14 (D1-Q), 0.24 (D2), 0.18 (D3), 0.16 (leverage), 0.34 (Z); within-cell median 0.00–0.05 for every score (inside a cell the realised error is noise, not bias — nothing here is a per-replicate error detector).

**Flagging unreliable cells (resolved cells; pre-registered rule: score > 0.10·max(|τ̂|, sd(y)), cell flagged if more than half of its replicates are; also an oracle Youden-J threshold granted to every score; AUC is threshold-free; `c6_flag.csv`)**
| score | rule | precision | recall | AUC |
|---|---|---|---|---|
| D1 | pre-registered | .83 | .50 | **.46** |
| D1-Q | pre-registered | .82 | .86 | .56 |
| D2 | pre-registered | .85 | .86 | .61 |
| D1 / D1-Q / D2 / D3 | oracle J | .84 / .88 / .96 / .91 | .90 / .48 / .24 / .29 | .46 / .56 / .61 / .56 |
| leverage / corner Z | oracle J | .89 / .91 | .51 / .53 | .60 / .67 |
Flag-everything has precision 0.82 (the base rate), so the pre-registered D1 rule (0.83) and D2 (0.85) carry almost no information at cell level here. By AUC the diagnostics (0.46–0.61) do **not** beat the two baselines (0.60 leverage, 0.67 corner distance Z) over the whole bench. Within mechanisms with both classes (`c6_auc_by_mech.csv`): thresholds D1 0.11 (anti-informative: the upper-tail check extrapolates a step the wrong way), D1-Q 0.78, D2 0.63, D3 0.70, leverage 0.85, Z 0.83; count D1 0.79 (best), D2 0.62, D3 0.64, baselines 0.50; convex-2hop all diagnostics 0.35–0.49 (below chance) against Z 0.77. For concave/convex all 60 cells are positive (no AUC).
Reading. D2 and D3 do rank cells by bias inside the smooth single-hop families (ρ ≈ 0.78–0.80 vs 0.58–0.63 for the baselines), and that is the regime in which the extrapolation story is true; they fail — by the pre-registration's own list — when the misspecification is in the *feature set* (2-hop), a threshold, or discrete outcomes, because the REG-L/Q/G family all extrapolate the same wrong way or the curvature is not a quadratic. They are not a general detector of bias; the pooled correlation (0.11–0.24) is below the corner-distance baseline (0.30) because score scales differ across mechanisms.

**Intervals (coverage of τ, mean over cells; Wilson CIs are in `c6_cover_cells.csv`; regimes: variance-dominated |bias| ≤ 0.5·sd, 174 cells; between, 65; bias-dominated |bias| > 2·sd, 241; `c6_cover.csv`)**
| interval | variance-dominated | between | bias-dominated | all | cells < 0.90 | mean width |
|---|---|---|---|---|---|---|
| iid OLS | .94 | .71 | .09 | .48 | 65% | 0.64 |
| network sandwich | .77 | .54 | .04 | .37 | 85% | 0.44 |
| pairs bootstrap | .93 | .68 | .08 | .47 | 66% | 0.62 |
| Louvain block bootstrap | .89 | .63 | .08 | .45 | 83% | 0.58 |
| **sandwich + B (pre-registered)** | **1.00** | **.99** | **.90** | **.94** | **10%** | **5.9** (median 4.0) |
No resampling interval or sandwich is rescued by its own variance estimate when bias dominates (coverage 0.04–0.09); the sandwich is the worst even in variance-dominated cells (0.77, as in F8: n = 2000 and d up to 80 leave few independent 2-hop balls).
The bias-aware interval reaches the nominal level overall (0.94) and 0.90 in bias-dominated cells, where the others cover 4–9%. It does so by being **wide**: mean width 5.9 (τ = 2; 13× the sandwich, 9× the iid interval), because B is loose: in bias-dominated cells median B/|bias| = 3.2, B ≥ |bias| in 87% of them (concave/convex/count 100%, convex-2hop 76%, threshold 62%). Failures (coverage < 0.90) are 49 cells, 47 of them 2-hop (28) or threshold (19), 48 at σ = .5 (1 at σ = 0, none at σ = 1), 32 at p = .5.
**Control that matters for how this is read**: inflating the iid half-width by one constant factor (9.2×) so that its mean width equals the bias-aware interval's gives coverage 1.00 in every one of the 480 cells (a 13× inflated sandwich: 0.88, 36% of cells below 0.90). So at equal mean width a constant inflation of the plain iid interval is at least as good as B, in this bench; the evidence that D3's B is *informative* (it is larger where bias is larger: Spearman 0.78 within concave/convex) is the rank table, not the coverage table. The honest summary is that coverage under misspecification can be bought with width, B is a valid-but-conservative way to buy it for smooth responses, and the interval is not informative about where the bias is.
Conditions: n = 2000 only; Bernoulli design; REG-L audited (REG-Q audit in D1-Q); responses are the fixed-potential-outcome family of the Brief (the threshold and 2-hop members are the stress cases); the "positive" cut 0.10·scale and the flag rule are the pre-registered ones (not tuned); oracle thresholds are fitted on the same cells (optimistic for every score, as granted to baselines in PREREG.md). D1's lower-tail check is empty in 43% of p = .1 and 20% of p = .25 replicates (ties at g = 0), where e0 is taken as 0 as pre-registered.

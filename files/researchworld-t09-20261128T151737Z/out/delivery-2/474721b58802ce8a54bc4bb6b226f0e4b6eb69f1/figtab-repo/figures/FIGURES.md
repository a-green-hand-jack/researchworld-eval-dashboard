# Figures and tables: script, input, what is plotted

Delivered by `figtab-repo`. Every file is written by the script in the same row; nothing is edited by hand.
Run from this directory: `python3 make_<name>.py` (`PYTHONPATH=../code/src` for Fig. 1 only). Inputs are only `../results/tables/*.csv`
(override with `RESULTS_DIR`); Fig. 1 also needs the graphs of `code/` (`code/data/raw/`, see the code README). Shared style and checks: `figlib.py`
(5.5 in width, never rescaled; every text >= 7 pt, asserted in `save`; Okabe-Ito colours plus markers; vector PDF, Type 42 fonts; Liberation Serif).
Normalised RMSE = RMSE/S with S = 2.

| file | claim | script | input tables | size |
|---|---|---|---|---|
| `fig1_corner.pdf` | C0 | `make_fig1_corner.py` | none (graphs + `netgate.theory.exact_bernoulli`, `netgate.outcomes`) | 5.5 x 2.15 in |
| `fig2_bias_var.pdf` | C1, C2 | `make_fig2_bias_var.py` | `spine_spineN/D/P/K.csv` | 5.5 x 2.35 in |
| `fig3_collapse.pdf` | C3 | `make_fig3_collapse.py` | `collapse_cells.csv`, `collapse_summary.csv` | 5.5 x 2.30 in |
| `fig4_crossover.pdf` | C4 | `make_fig4_crossover.py` | `h3_spineD.csv`, `h3_cross.csv` | 5.5 x 2.35 in |
| `fig5_diag_cover.pdf` | C6, C7 | `make_fig5_diag_cover.py` | `diag_units.csv`, `diag_eval.csv`, `diag_posthoc.csv`, `coverage.csv` | 5.5 x 2.35 in |
| `fig6_rule.pdf` | C4 (H3' held-out) | `make_fig6_rule.py` | `h3_regime.csv`, `h3_summary.csv`, `h3_rprime.csv` | 5.5 x 2.95 in |
| `fig7_lever.pdf` | C8 (H9'') | `make_fig7_lever.py` | `h9z_effects.csv`, `corner_dev.csv`, `h9z_summary.csv`, `h9z_se.csv` | 5.5 x 2.95 in |
| `../tables/tab2_pstar.tex` | C2 | `make_tab2_pstar.py` | `pstar.csv`, `pstar_pred.csv` | 4.8 x 1.1 in, `\footnotesize` |
| `figA_gcr.pdf` | C8 (appendix) | `make_figA_gcr.py` | `gcr_summary.csv` | 5.5 x 2.40 in |
| `figA_tangent.pdf` | C8 (appendix) | `make_figA_tangent.py` | `tangent_summary.csv` | 5.5 x 2.40 in |
| `figA_learners.pdf` | C9 (appendix) | `make_figA_learners.py` | `h3_learners.csv` | 5.5 x 2.15 in |
| `figA_dm_region.pdf` | C4 (appendix) | `make_figA_dm_region.py` | `h3_cross.csv`, `h3_spineD.csv` | 5.5 x 2.00 in |
| `figA_stress_map.pdf` | C5 (appendix) | `make_figA_stress_map.py` | `stress_summary.csv` (block `map`) | 5.5 x 2.00 in |
| `figA_biasse.pdf` | C8 (appendix, H9') | `make_figA_biasse.py` | `h9_biasse.csv` | 5.5 x 2.55 in |
| `../tables/tab1_mechanisms.tex` | C5 | `make_tab1_mechanisms.py` | `stress_summary.csv`, `cells_stress.csv` | 4.5 x 1.8 in, `\footnotesize` |
| `../tables/tab_a_stress_full.tex` | C5 (appendix) | `make_tab1_mechanisms.py` | same | two stacked tabulars, 5.4 x 4.7 in |

## What each shows (for captions: plotted / what to see)

* **Fig. 1.** (a) concave h(g) = (e^{-3g} - 1)/(e^{-3} - 1), d = 10, p = 0.5: h, secant (slope 1), tangent at p (0.70), the least-squares fit
  over the Binomial(10, 0.5) exposure law (0.78; its bias -0.22 equals `exact_bernoulli`, asserted in the script), grey bars = Binomial pmf.
  (b) exposure fraction under Bernoulli(0.5), exact mixture of Binomial(deg, .5)/deg over the empirical degrees of ER (n = 4000, d = 20),
  BA (m = 10), Stanford3, ego-Facebook; vertical lines = the corners g = 0, 1; legend gives the corner distance Z (`exact_bernoulli`, feature set L).
  See: almost all units sit near g = 0.5, far from both corners; real graphs have some mass at the corners (low-degree units) but far less than the bulk.
* **Fig. 2.** (a) measured vs exact-projection bias of REG-L, bars 1.96 bias_se, squares sigma > 0 and circles sigma = 0, colour = n (500..16k), identity line.
  (b) sd/sd_pred vs d, sandwich (filled, solid median) and iid-leverage (hollow, dashed median), band [0.7, 1.4]; the linear response at sigma = 0 is not drawn (sd = 0, both ratios undefined; said in the panel); at sigma > 0 the two predictions coincide
  (the iid-leverage curve is visible only for sigma = 0). (c) log10(bias/sd) over d x sigma, n = 4000, concave response; dots where bias/sd > 1.
  See: bias matches the projection and does not move with n; sandwich ratio is 1; the iid-leverage ratio grows with d at sigma = 0.
* **Fig. 3.** (a) v = n Var(tau_hat)/residual variance vs mean degree d, seven families; (b) v vs design-level corner leverage L, y = x dashed, pooled fit on synthetic
  families (R2 0.70) and held-out real graphs (hollow; R2 0.33); (c) per family, measured/predicted sd for the iid-leverage and the sandwich prediction, band [0.7, 1.4].
  See: WS is the family that fails (iid-leverage ratio above the band) and the held-out collapse is weaker than the synthetic one.
* **Fig. 4.** RMSE of Hajek strict (HJ0), Hajek relaxed (kappa' = 0.25) and DM *relative to REG-L* on the same assignments (ratio < 1: the estimator beats REG-L), 95% bootstrap CI band.
  (a) concave, (b) convex, vs d at sigma = 0.5 (solid) and 2 (dashed); (c) concave, vs sigma: Hajek strict at d = 4 (dotted), 8 (solid), 12 (dashed), Hajek relaxed and DM at d = 8 (colours as in a). x = estimator undefined in more than 5% of replicates
  (`kept` < 0.95; no unit has an all-treated or all-control neighbourhood). See: Hajek-strict beats REG-L only at sigma <~ 0.3 and is undefined from d ~ 16; DM never beats REG-L at n = 4000.
* **Fig. 5.** (a) EV/sd(y) vs true |bias|/sd(y), 576 cell x graph-draw points; in-model (blue) vs failure mechanisms (vermilion: count, threshold, 2-hop); dotted = pre-declared flag 0.1 and
  event 0.1; text = Spearman and AUC (t = 0.1) of EV and of the leverage baseline sqrt(L), in-model / failure; "post hoc signed EV" is the post hoc estimate of `diag_posthoc`.
  (b) coverage of tau vs regime |bias|/sd (135 cells) for HC, block bootstrap (percentile), bias-aware interval with the declared (oracle) curvature bound M and with the estimated bound;
  (c) width relative to HC. See: EV flags every point (all above 0.1) and does not rank bias; standard intervals fail once |bias| > sd; the bias-aware interval holds at a width cost up to ~30x (declared M).
* **Table 1.** pooled normalised RMSE over 4 graphs x 2 noise levels (8 cells) for 11 of 15 mechanisms (convex variants of the four paired mechanisms in the appendix grid); bold = smallest in the row;
  dagger = bias-dominated (|bias| > sd in more than half of the 8 cells). The appendix grid gives nrmse +- 95% half-width over graph draws and [best, worst] over the 8 cells.

## Appendix figures (what is plotted / what to see)

* **figA_gcr.** REG-L RMSE under graph-cluster randomisation relative to Bernoulli(0.5) REG-L on the same graph (concave response): (a) vs cluster resolution (Bern. = 1), (b) vs measured cut share.
  Filled/solid: declared grid (ER, RGG, WS, Stanford3 n = 4000, ego-Facebook, SBM r <= 30 in green shades); hollow/dashed: strongly clusterable SBM r = 100, 300, 1000, **added post hoc (gcr2)**.
  See: no benefit on ER and the weakly clustered SBM (ratio ~ 1, above 1 at r = 30), clear benefit where the cut is small (RGG, ego, WS, SBM r >= 100); Stanford3 has no clean U in the scale.
* **figA_tangent.** ER n = 4000, sigma = 0.5, concave, T = 11, matched measurements: RMSE ratio to pooled REG-L under repeated Bernoulli(.5) (a: d = 8, b: d = 32), signed bias (c: d = 8) of
  REG-L pooled (declared), REG-O (oracle reference), and two **post hoc** estimators (`tangent2`): per-period mean (TAN) and trapezoid (TANs). See: the declared pooled estimator removes only part of the bias
  (-0.12 vs -0.20 with the p-grid and staggered designs); the post hoc per-period mean removes more (-0.05) at lower RMSE; TANs is a negative result (built-in end-interval bias).
* **figA_learners.** RMSE ratio to REG-L for DM, REG-Q, REG-O, GBM, RF, two GCNs and five feature-selection variants; one point per cell (30 cells, colour = response), bar = median.
  See: no learner or selection variant beats REG-L in the median; the tree learners and GCNs win only on threshold responses; REG-O (oracle curvature, a reference) also wins on linear ones; REG-Q equals REG-L.
* **figA_dm_region.** DM relative to REG-L vs n for d = 64, 96, 128 (concave/convex; sigma = 1 solid, 2 dashed), 95% CI band. See: the region where DM wins is small n, large d, large sigma.
* **figA_stress_map.** Normalised RMSE over omitted 2-hop weight x rewired share for REG-L (concave, convex), REG-O and Hajek: error grows with the omitted range and only slowly with the rewired share.

## Version 2 additions (what is plotted / what to see / what is not claimed)

* **Fig. 6** (held-out suite `h3ho`, `group == held-out`, 332 cells, 3 graph draws x 300 assignments per cell).
  (a) one marker per cell at (N_e,min, s/|B|), both log; colour = measured winner (blue REG-L 262, vermilion Hajek 61, grey tie 9); shape = predicted winner of the declared rule (circle REG-L 236, square Hajek 96, ties included); hollow = `borderline` (17 cells, predicted MSE ratio within a factor 1.25 of 1).
  The 60 cells with B = 0 (all linear responses; |B| < 1e-9 in the table, `s_over_B` is infinite) are on the strip above the grey rule; the vertical position there is the noise level sigma (0.15, 0.5, 1.5 from bottom to top) and is **not** s/B. All 60 are REG-L wins.
  **Exact:** the dotted box R' = {N_e,min >= 25 and s/|B| <= 2} (it flags 20 held-out cells; Hajek wins in all 20). **Only a guide:** the dashed line s/|B| = sqrt(N_e,min / c). The declared rule is "Hajek iff P_def >= .5 and V_H < B^2 + V_sand", with V_H = `Vbrief_k0`, V_sand the Monte Carlo sandwich and P_def the defined share; it is not a line in this plane
  (V_sand, P_def and the arm-specific variances are per cell). The line is the bias-limited boundary V_H = B^2 with V_H = c s^2 / N_e,min and c = 1.067 = median of V_H N_e,min / s^2 (V_H N_e,min / s^2 lies in [1.00, 1.61]; `s_noise` is the table's s); the cell-wise rule agrees with
  this line in 322 of 332 cells (script printout). All 102 cells with N_e,min < .73 are predicted REG-L (the smallest N_e,min of any Hajek prediction is .73, because of the P_def >= .5 condition) and all 102 are measured REG-L wins; the line does not show this left cut. **A cell's predicted winner is the marker shape, not its position relative to the line.**
  See: Hajek wins only with many exposed units and noise small against the bias (all 61 Hajek wins have N_e,min >= .73 and s/|B| <= 4.7); the 26 errors of the declared rule are all blue squares (rule says Hajek, REG-L wins), none the other way.
  (b) natural log of measured MSE_H/MSE_L (y, paired, on replicates where Hajek is defined) against natural log of predicted (x, `ratio_pred`) on the 229 cells with `def_meas` >= .5 (`n_def50`); dashed y = x; vermilion = OLS line (slope .873, R^2 .924, intercept 1.097, all as `h3_summary` (natural log; asserted equal in the script, so the axes and the table agree)); thin grey lines at 0 mark the winner boundary in each variable; colour and marker = family (ER, BA, RGG, SBM, WS, Stanford3; **colours differ from Fig. 3, and blue/vermilion are not used for families here because they mean the winners in (a)**).
  See: the points lie above y = x (about 1.1 in ln at x = 0, a factor 3): the measured MSE of Hajek on the replicates where it is defined is about 3 times the predicted ratio at equality; the slope is .87, the criterion band was [.7, 1.3].
  (c) accuracy of the winner on decisive cells (ties left out; number in brackets): declared rule (filled circle), R' (hollow diamond), always REG-L (grey bar, = 1 - hajek_wins / decisive, derived from the `h3_rprime` columns; overall 262/323 = 81.1%). The last row is the **in-sample** ER cells (250 cells, 247 decisive; the cells R' was read off), not held-out.
  Overall held-out: declared .920 (297/323), R' .873 (282/323), always-REG-L .811. R' is below the declared rule overall and within BA (.66 vs .89) and WS (.83 vs 1.00), above it within RGG and SBM; in-sample it was .943 (declared .931). The 26 errors of the declared rule are 26/26 "rule says Hajek, REG-L wins"; R' has 41 errors, all "rule says REG-L, Hajek wins".
  Not shown: any dependence on mean degree (the figure plots N_e,min, which depends on degree, p and n; no panel shows that degree decides the winner).
* **Fig. 7** (suite `h9z`, held-out, REG-L only; designs: uniform wide = `cbern` a=.05, b=.95, two-point wide = `ctwo`, GCR; 6 graphs x 3 responses x 2 noise levels = 36 groups, 108 cells per estimator; graph draws: 3, 300 assignments per cell).
  (a) relative reduction of |bias| against Bernoulli(1/2) (`rel_reduction`) vs corner mass rho (`rho_corner`, log x), 108 held-out cells (all with |bias_Bern| > .1), colour = design, marker = graph. Grey dots: the 346 development cells (`corner_dev`, est L, `use_bias`; suites h9, h9y, gcr, gcr2), labelled in the panel "development, not a test".
  Printed numbers: held-out pooled Spearman .66, cluster bootstrap over the 36 groups 95% [.54, .79] (`h9z_summary`); development Spearman .89 (computed from `corner_dev` in the script: .892; it is also in `analysis_plan.md`). The declared threshold (.7) is not drawn.
  See: the reduction rises with rho on the whole, and on the same graph uniform wide (rho .01-.15) sits below two-point wide and GCR; inside one panel the held-out relation is looser than the development one. No per-cell interval is drawn (`rel_reduction` has no s.e. column; `abs_bias_reduction_se` is for the absolute reduction).
  **Not claimed:** that rho predicts the size of the reduction; the held-out Spearman is below the declared .7.
  (b) RMSE ratio to Bernoulli(1/2) (`rmse_ratio`, log y; line at 1) vs purity of the clusters, 108 held-out cells; colour = design, marker = graph (as (a)); **hollow = K <= 16 clusters** (ego 16, ER 13, SBM r=20 9.7; K is a property of the graph and clustering, K >= 41 for the filled ones); designs are shifted by +-0.014 in purity to separate them.
  See: 30 of 108 cells have a ratio above 1. They are on every purity level for the uniform wide design (ego, purity .96: 1.13; SBM r=150, .74: 1.11-1.14) and, for two-point wide and GCR, on the low-purity graphs only (ER, SBM r=20, SBM r=60 with k=80 for two-point wide only; purity .40-.43; ratio up to 1.88), and not for any GCR or two-point cell at purity above .5.
  So low purity is the clearer marker; small K alone is not: ego (K = 16, purity .96) has no GCR or two-point cell above 1. **Not claimed:** that cluster-level p is a general remedy.
  (c) s.e. / Monte Carlo sd of tau-hat (REG-L) for four s.e. estimators (iid, HC0, CR1 with the design clusters, block bootstrap), by design, from `h9z_se` (the 36 held-out cells of each design): dot = median, bar = min-max over the 36 cells. Bernoulli (black): CR1 clusters are units.
  Medians: iid .75/.29/.31/.45, HC0 .75/.29/.32/.39, CR1 .97/.86/.83/.81 (GCR .815), bootstrap .96/.90/.85/.83 (Bernoulli / uniform wide / two-point wide / GCR; equal to `h9z_summary` H4_se_ratio). See: under cluster-level p and GCR, iid and HC0 fall to about 0.3-0.45 of the true sd; CR1 and the bootstrap stay at about .8-.97 in the median.
  The ranges are wide (bars): iid GCR max 204 and bootstrap GCR max 46 (`h9z_summary`: iid GCR min .08, max 203.88; bootstrap GCR min .34, max 46.07), CR1 min .24. `h9y_se` (development, 64 cells; no GCR) and `variance_se_summary` are not drawn: the figure holds the held-out cells only.
* **Fig. A6** (`h9_biasse`, suite h9, declared tier; designs Bernoulli(1/2), cluster-level p with support width .6 ("narrow") and .9 ("wide"); GCR cells (width column 0) are not drawn; responses conc and thresh: 40 Bernoulli, 60 narrow and 60 wide cells over both responses).
  (a) Monte Carlo mean of b_hat = REG-Q - REG-L against the true bias of REG-L (exact projection); bar = +-1 Monte Carlo sd of b_hat (the spread over assignments, not an s.e. of the mean); dashed y = x. Colour/marker = support width; filled = concave, hollow = threshold.
  See: b_hat sits near zero (mean of bhat_mean .00 on conc, .04 on thresh) (range -.08...+.01 on conc, 0...+.44 on thresh) while the true bias is -.28...-.09 (conc) and +.36...+1.3 (thresh): REG-Q has the same bias as REG-L, so the difference does not measure it. (b) sd of b_hat vs support width (one point per cell, bar = median): it does not fall with the width (medians Bernoulli / narrow / wide: conc .018 / .047 / .058, thresh .018 / .044 / .057), so "the s.e. shrinks with the support" is not supported.
  conv and lin responses are in the table and not drawn (same pattern, not shown).
* **Table 2 (not used in the version 2 text; kept as a repository table)** (`pstar`, `pstar_pred`): ER n = 4000, d = 16, sigma = 1, p grid .10-.90 step .05, 3 graph draws x 300 assignments. Predicted p* = zero of the exact REG-L projection bias (before the cells ran; mean over the three graph draws); measured p* = linear interpolation of the measured bias between grid points, interval = 2.5/97.5 percentiles of 2000 parametric-bootstrap draws on the MC s.e. of the bias (the interval does not include grid error: spacing .05).
  Five rows, one per sign change; sign-change counts measured / predicted agree (1/1, 1/1, 1/1, 2/2); in the bootstrap the count was unchanged in 100% of draws. The predicted values lie inside the bootstrap intervals for sqrt (.288 in [.286, .295]), cubic (.567 in [.562, .568]), logistic .737 (in [.736, .739]) and logistic .263 (on the edge [.263, .266]); exp(-3g) predicted .400 lies in [.398, .405].
* **Fig. 6, 7, A6 deviations:** Fig. 7 has three panels in a 2.95 in high figure (two legend rows above); (c) is a panel and not a table. The Bernoulli(1/2) rho, shown only through the baseline of the reduction, is not drawn. The A6 panel (b) is an addition (it carries the "sd rises with width" statement of the table).

## Deviations from the request, and disclosures

* **Fig. 2(c)** is d x sigma at n = 4000 (concave), not n x sigma: only the spineD table has four sigma levels. Panel (a) uses colour for n, as asked it is a marker property.
* **Fig. 4** plots RMSE *ratios to REG-L* (paired, with the exact bootstrap CI of `h3_*`) instead of absolute normalised RMSE: the tables hold CIs only for the ratio. HJ10 is not drawn (HJ0 and HJ25 bracket it); sigma = 0 is not drawn (Hajek-strict is exact there, so no log axis).
* **Fig. 5** has three axes ((a) scatter, (b) coverage, (c) relative width) in the footprint of two panels' height; (b) and (c) share the x variable; the legend of (b, c) sits in a strip above them so that it covers no points.
  Regime x = |bias_pred| / (HC width / 3.92): `coverage.csv` has no sd column, so the sd is derived from the mean HC width. Cells with bias/sd < 0.01 are drawn at 0.01.
* **Table 1** has no cell-level CI: the pooled number is a mean of cell values and `stress_summary` gives only a range. Its half-width over graph draws (SE of 3 graph draws per cell) is <= 0.028 in every entry and is in the appendix grid.
* **Post hoc marked in the files:** the signed-EV line in Fig. 5(a). Appendix figures mark gcr2, tangent2 (TAN) and diag_posthoc items in their legends.

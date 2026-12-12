# SUMMARY: the number each claim rests on

Owner: experiment-repo (analysis). Every number is printed by a script in `code/scripts/`; none is typed in by hand.
`summary :N` is line N of `results/summary_numbers.txt`, written by `code/scripts/summary_check.py` from `cells.csv`.
Other references name their file. `rev7/`, `rev9/`, `rev10/`, `rev11/`, `rev12/` are the revision folders of `results/`.

Labels follow the source: **measured** = printed by a run's check; **derived** = a formula or difference of printed values,
as the line says; **exploratory** = not pre-registered. "Not run" = no result exists.

## C1 Decomposition is predictive

| Number | Label | Where |
|---|---|---|
| (a) log-slope of RMSE in n, sbm_sparse, linear, p = 0.5: REG-L −0.474, REG-A −0.476 (expected −0.5) | measured | summary :6, :8 |
| (a) log-slope of sd in d, rr graphs, d = 5 to 80, REG-L: 0.469; d = 10 to 80: 0.461 (expected +0.5) | measured | summary :11 |
| (a) sd / iid leverage formula, 50 cells: REG-L median 0.994 (0.873 to 1.085); REG-A 1.007 (0.825 to 1.121) | derived | summary :2–3 |
| (b) design SD / HC1 RMS SE, σ_idio = 0, 720 cells: median 1.87 (0.74 to 7.24); saturating 2.17, sigmoid 1.78, two_hop 1.79, equilibrium 1.88 | measured | summary :14–18 |
| (b) measured SD / sandwich prediction, 768 cells: median 1.007 (0.89 to 1.82) | derived | summary :20 |
| (b) measured SD / iid formula, 768 cells: median 1.003 (0.32 to 1.58) | derived | summary :21 |
| (c) bias against the exact projection (H2): 8 of 4320 cells with \|z\| > 3 (about 12 expected); largest difference 1.216 (degree cells) | derived | summary :25–26 |
| (c) projection bias, sigmoid, d = 40: 1.2200 at n = 2000, 1.2180 at n = 5000 (plateau in n) | derived | summary :39 |

## C2 Bias dominates unless noise is large

| Number | Label | Where |
|---|---|---|
| bias² / (bias² + sd²), REG-A, σ = 1, main, of 30 cells (bias-dominated cells in brackets): linear 0.001 (0), interaction 0.002 (0), saturating 0.405 (5), sigmoid 0.512 (12), two_hop 0.791 (26), equilibrium 0.549 (16) | measured | summary :46–51 |
| σ = 3 (robustness), of 6 cells: sigmoid 0.707 (6), two_hop 0.740 (4), equilibrium 0.391 (1), saturating 0.051 (0) | measured | summary :58–63 |
| σ = 0 (no noise), misspecified mechanisms: bias dominates in 30 of 30 cells each | measured | summary :54–57 |

Not run: the κ × σ_idio regime map. Only σ ∈ {0, 1, 3} at the fixed shapes was run.

## C3 One-coordinate collapse

| Number | Label | Where |
|---|---|---|
| H1′ as pre-registered: gap between er and rr bias at matched d_h must be ≤ 0.01 at every point. It fails for all four mechanisms: equilibrium −0.034 (er_d5); two_hop −0.062 (er_d5), −0.012 (er_d10); saturating 0.012 (er_d5); sigmoid −0.049 (er_d5), −0.048 (er_d10), −0.018 (er_d20) | derived | rev7/collapse.txt :18–37 (gap_at_dh column; er_d5 at :18–21) |
| Exploratory: fit bias = a + b / d_h, max \|residual\|: equilibrium 0.026, two_hop 0.047, saturating 0.009, sigmoid 0.195 | exploratory | rev7/collapse.txt :42–45 |
| Exploratory: fit in 1 / d_mean, max \|residual\|: 0.002, 0.001, 0.031, 0.239 (same order) | exploratory | rev7/collapse.txt :48–51 |

The H1′ gap test uses the degree graphs (rr and er, n = 2000) only. Not run: H1′ on SBM, BA, WS, Stanford3 and ego-Facebook,
and any out-of-sample check (the outline asks for both). The exploratory fits are in-sample.

## C4 Regression vs HT crossover

| Number | Label | Where |
|---|---|---|
| oracle HT first below REG-A, smallest mean degree: at p = 0.5 only sigmoid crosses, at d = 5; the other mechanisms cross at p = 0.1, 0.7 or 0.9 (table :66–71) | measured | summary :66–71 |
| declared-rule Hájek below REG-A, p = 0.5: sigmoid on 9 of 10 graphs (the exception er_d5); linear, interaction, saturating, two_hop, equilibrium on 0 of 10 | derived | summary :112–121 (sigmoid); :76–85, :88–97, :100–109, :124–133, :136–145 (others) |
| DM above REG-A, p = 0.5, all 10 graphs, for linear, interaction, saturating, two_hop and equilibrium (linear, d = 5: DM 1.00 vs REG-A 0.10) | derived | summary :76–85 (linear); the same ranges as above |
| sigmoid, p = 0.5: DM at or below REG-A on the six graphs with d ≥ 20 (REG-A 1.01 to 1.43); sigmoid projection bias at d = 40: 1.22 | derived | summary :116–121; rev7/collapse.txt :33 |
| HT and HAJ undefined draws, degree graphs (n = 2000, σ = 1). At the declared rule: no undefined draw in any cell where a rule exists (HT and HAJ: 0 of 36 at p = 0.3, 0 of 60 at p = 0.5, 0 of 36 at p = 0.7); no rule at p = 0.1 or 0.9. At the oracle q, HT is undefined in 30 of 34 cells (p = 0.1), 24 of 60 (0.3), 0 of 60 (0.5), 31 of 60 (0.7), 30 of 33 (0.9); HAJ in 31 of 34, 38 of 60, 9 of 60, 37 of 60, 30 of 33 | measured | summary :149–158 |

All values are RMSE, not normalised. Degrees 5 to 80 (the bridge graphs rr_d3 and rr_d4 are not in these tables). The oracle
HT q is chosen on the replications it is scored on, so the oracle figures are optimistic by design (pre-registration H8).

## C5 Design and model knobs

| Number | Label | Where |
|---|---|---|
| (a) normalised RMSE by cluster scale: curves in `rev9/scale_check.txt`; U-shape test on 20 curves (4 graphs × 5 methods): interior minimum on 9; sbm_sparse on none of its 5 | measured | rev9/scale_check.txt :53–75 (curves), :101–121 (test), :112–116 (sbm_sparse) |
| (a) tails P(\|err\| > 0.5), quantiles, undefined share by K | measured | rev9/scale_tail_check.txt, rev9/scale_tail.csv (not quoted here) |
| (b) REG-Q / REG-L median RMSE ratio: d = 5 to 10, 0.99 to 1.01; d = 20 to 80, 1.00 to 1.03 | measured | summary :161–166 |
| (b) design SD, REG-Q / REG-L, d ≥ 20, ratio of medians by p: 12.0 (p = 0.1), 3.9 (0.3), 1.02 (0.5), 4.0 (0.7), 12.0 (0.9) | derived | summary :168–172 |
| (b) REG-ML / REG-L RMSE ratio: linear 3.9 to 4.6; interaction 0.98 to 4.6; two_hop 1.15 to 1.69 (over p) | measured | summary :176–181 |
| (b) projection_ml, noise-free, p = 0.5, median over six graphs, \|bias\| REG-L vs REG-ML: sigmoid 0.464 vs 0.011; saturating 0.084 vs 0.051; two_hop 0.726 vs 0.566; equilibrium 0.387 vs 0.336; linear 0.000 vs 0.072; interaction 0.001 vs 0.126 | measured | summary :187–192 |
| (b) projection_ml, design SD ratio REG-ML / REG-L (median over graphs): two_hop 2.35, equilibrium 2.41, sigmoid 0.20, saturating 1.08, interaction 0.98; linear n/a (REG-L sd is 0) | derived | summary :187–192 |
| (c) STAG, GCN, REG-G | not run | — |

## C6 Mechanism and graph-misspecification map

Normalised RMSE, σ = 1, p = 0.5, median over the six main graphs (`summary :196–201`, the printed Table 1):

| Mechanism | DM | REG-A | REG-O | HAJ_decl |
|---|---|---|---|---|
| linear | 0.334 | 0.047 | 0.047 | 0.137 |
| interaction | 0.375 | 0.032 | 0.032 | 0.134 |
| saturating | 0.334 | 0.057 | 0.047 | 0.154 |
| sigmoid | 0.334 | 0.217 | 0.029 | 0.123 |
| two_hop | 0.484 | 0.230 | 0.079 | 0.277 |
| equilibrium | 0.327 | 0.158 | 0.030 | 0.224 |

HAJ_decl is the Hájek estimator at each graph's own declared q (median over the six graphs; the q is 0.6, 0.8 or 1.0 by graph). Measured. For linear and interaction, REG-A matches REG-O at the printed precision. Not run: the named stress tests (threshold,
degree-multiplicative, heterogeneous direct effect, homophily).

H4 (pre-registration rev. 11): REG-A on the observed graph with a fraction q of wrong edges, range 1 and range 1+2, p = 0.5,
γ = 1, σ = 1, 500 replications per cell, four degree graphs (er_d10, rr_d10, er_d40, rr_d40; n = 2000). Monte Carlo errors are
printed beside each value in `rev11/h4_check.txt`; the long table is `rev11/h4_cells.csv`.

| Number | Label | Where |
|---|---|---|
| q = 0 reproduces H6b's est_r1 and est_r2 on all 12000 replications (four graphs, six mechanisms, 500 each); largest difference 5.0e-6 (tolerance 1e-5) | measured | rev11/h4_check.txt :2 |
| Share of true edges kept at q = 0.05, 0.1, 0.2, 0.4: 0.95, 0.90–0.91, 0.82, 0.67 | measured | rev11/h4_check.txt :6, :38, :70, :102 |
| Range 1 bias at q = 0 and q = 0.1, er_d10: linear 0.004 and −0.092; saturating −0.117 and −0.200; interaction −0.009 and −0.153; two_hop −0.900 and −0.990. Grows with q on all four graphs for these four mechanisms | measured | rev11/h4_check.txt :9–13 (er_d10); :41–45, :73–77, :105–109 (others) |
| Range 1, criterion RMSE(0.1) ≤ 1.1 RMSE(0), holds of 4 graphs: sigmoid 4 (ratio 0.77–0.83); equilibrium 4 (1.08–1.10); two_hop 3 (1.09–1.10); linear 2 (1.06–1.19); interaction 1 (1.09–1.47); saturating 0 (1.14–1.34) | derived | rev11/h4_check.txt :136–141 |
| Range 1+2, criterion holds of 4 graphs: linear, saturating, interaction and equilibrium 4 each; sigmoid 4 (0.83–0.99); two_hop 2 (0.96–1.19). At d = 40 the RMSE here is 1.8–2.2 at every q (unexpected result 8), so a holding ratio there says little | derived | rev11/h4_check.txt :142–147 |
| Two-hop prior, range 1 (pre-registered: supported only if the criterion fails on every graph): ratios 1.098 (er_d10), 1.087 (er_d40), 1.102 (rr_d10), 1.086 (rr_d40); it fails on rr_d10 only, so the prior is not supported. The rr_d10 ratio is 0.002 above the threshold; its Monte Carlo error is about 0.01 (derived from the RMSE errors at :60, unpaired), so this failure is at the threshold | derived | rev11/h4_check.txt :150–154; :56–61 (rr_d10 RMSE) |

## C7 Diagnostic and bias-aware interval

| Number | Label | Where |
|---|---|---|
| H6 holds in 230 of 300 cells; H6b in 283 of 300; H6c in 121 of 300 (coverage ≥ 0.93) | measured | rev9/h6b_check.txt :308; rev9/h6c_check.txt :310 |
| H6c misses: 179 cells; two_hop 50, equilibrium 45, sigmoid 43, saturating 36, linear 3, interaction 2 | measured | rev9/h6c_check.txt :355 |
| H6 and H6b half-width relative to HC1, median over the 50 cells of each mechanism: H6 1.68 to 2.56 (linear 1.69, interaction 2.04, saturating 1.92, sigmoid 2.56, two_hop 1.70, equilibrium 1.68); H6b 8.34 to 8.84 (pooled median over the 300 cells, derived from rev9/h6_cells.csv: H6b 8.69, H6 1.93) | measured | Table 2 (tables/table2_intervals.tex, from rev9/h6_cells.csv) |
| H6b half-width relative to HC1, mean over cells of the cell median: 4.0 (d = 5 and 10, by mechanism 3.9 to 4.6); 21.3 to 21.8 (d = 20 to 80) | measured | rev9/h6_width.txt :3–24 |
| H6c half-width relative to HC1: 1.009 to 1.013 by mechanism; H6c holds in 121 cells against HC1's 114 (the H9 control table's HC1 column, summed) | measured | rev9/h6c_check.txt :310, :314–320; rev10/h9_width_control.txt :15–21 |
| H6 misses by mechanism: two_hop 30 of 50, equilibrium (feedback) 21, sigmoid 10, saturating 9, linear 0, interaction 0; H6b misses: 17, all at d = 5 (13) or d = 10 (4): two_hop 8, equilibrium 5, sigmoid 4 | measured | rev9/h6b_check.txt :313–318; rev9/h6_width.txt :45 |
| H7, REG-A: 59 of 216 cells bias-dominated; HC1 coverage in them 0.332, all 59 below 0.93; oracle 0.368 | measured | rev9/h7_check.txt :3, :6 |
| H7, REG-L: 125 of 216 cells bias-dominated; HC1 coverage in them 0.298, all 125 below 0.93 | measured | rev9/h7_check.txt :20, :23 |
| H9 check (a): \|E[est \| z] − truth\| ≤ b1 · M_true held in all 25000 replications of each of saturating and sigmoid (0 violations) | measured | rev10/h9_check.txt :7–9 |
| H9 coverage at M_true, of 50 cells per mechanism: saturating 50 (HC1 13), sigmoid 50 (HC1 5), linear 46 (HC1 46) | measured | rev10/h9_check.txt :33–36 |
| H9 half-width at M_true, median over cells, ratio to HC1: saturating 3.79, sigmoid 3.73 | measured | rev10/h9_check.txt :41–42 |
| H9 breakdown M*, median over replications, all six mechanisms: linear 5.68, interaction 9.76, saturating 5.56, sigmoid 6.19, two_hop 5.92, equilibrium 3.73 (the text's linear figure is 5.7; the saturating and sigmoid figures are 5.6 and 6.2) | measured | rev10/h9_check.txt :45–51 |
| H9 breakdown M*, median over the 50 cells of each mechanism of the cell median (Table 2's M* column): linear 5.4, interaction 9.5, saturating 5.5, sigmoid 6.1, two_hop 5.7, equilibrium 3.4 | measured | tables/table2_intervals.tex (from rev10/h9_cells.csv) |
| M* against the cell's own bias (exploratory, idea-repo request on experiment-repo#6): Spearman of the cell median M* with \|bias\|/SE within each mechanism: two_hop 0.99, equilibrium 0.98, sigmoid 0.69, saturating 0.47, interaction 0.25, linear 0.22 (bias/SE median 2.33, 1.19, 0.82, 0.68, 0.03, 0.03); across all 300 cells 0.18. M* rises with \|est\|/SE by construction, so part of this is the bias moving the estimate away from zero | measured | rev10/h9_mstar.txt :3–10; rev10/h9_mstar_cells.csv |
| H9 coverage, width ratio and M* at every M of the grid, per cell | measured | rev10/h9_by_M.csv; rev10/h9_check.txt :15–30 |
| Width-matched control (exploratory, post hoc): HC1 times a per-cell constant c = median H9 half-width / median HC1 half-width, at M_true. Holds in the same cells as H9: saturating 50 of 50 (H9 50, HC1 13), sigmoid 50 (50, 5), linear 46 (46, 46), interaction 46 (46, 46); in the 25 bias-dominated cells control and H9 both hold in 25 of 25, HC1 in none | measured | rev10/h9_width_control.txt :5–11 |
| Width-matched control at M = 20, all six mechanisms: H9 and control hold in all 300 cells (coverage 1.00) at 6.5 to 6.8 times HC1's width; HC1 holds in 114 of 300 (derived sum of the column); 92 bias-dominated cells, all held by both | measured | rev10/h9_width_control.txt :15–22 (table :16–21; :22) |
| Control width ratio, median over cells: saturating 3.79, sigmoid 3.72 (ratio of cell medians; h9_check's 3.79 and 3.73 are medians over replications of the per-replication ratio, :41–42) | measured | rev10/h9_width_control.txt :8–9; rev10/h9_check.txt :41–42 |
| H6e check (1): the range-1 estimate reproduces H6b's est_r1 to the six significant digits H6b stores, on 150000 of 150000 replications (largest unrounded gap 4.5e-5, at a value of 12.55; see the note on the tolerance below) | measured | rev12/h6e_check.txt :1–2 |
| H6e, 300 cells: Spearman correlation with \|bias\|: score S 0.120, leverage baseline L 0.177; difference S − L −0.057, paired bootstrap 95% interval [−0.187, 0.070]; the score does not beat leverage | measured | rev12/h6e_check.txt :38–39 |
| H6e flags at the 95th percentile of the 50 linear cells (threshold S 0.457, L 900): S flags 17 of 300 cells, precision 0.353, recall 0.065 (6 of 92 bias-dominated cells); L flags 18, precision 0, recall 0 | measured | rev12/h6e_check.txt :42–44 |
| H6e, equilibrium at p = 0.3 to 0.7: median S 0.015 to 0.031 against median \|bias\| 0.458 to 0.484 (the blind spot the addendum expects) | measured | rev12/h6e_check.txt :7–9 |
| H6e, sigmoid at p = 0.5: median S 0.304 against median \|bias\| 1.005; bias-dominated in 10 of 10 cells | measured | rev12/h6e_check.txt :28 |
| H6e, bias-dominated cells and cells flagged by S, by mechanism: linear 0 and 3; interaction 0 and 2; saturating 9 and 3; sigmoid 16 and 4; two_hop 41 and 3; equilibrium 26 and 2 (of 50 each) | measured | rev12/h6e_check.txt :48–53 |

H9 is a benchmark, not an estimator. Its criterion uses the true curvature M_true, which is an oracle. The printed M* sits
below M_true for saturating and sigmoid. The pre-registration sets no ordering for M*, so this is reported as a result.

The width-matched control reproduces H9's coverage cell for cell here, so in these cells H9's per-replication allowance adds no
coverage beyond a constant inflation at the same median width. The test has little power: at the 0.93 criterion most cells hold
at width ratios of 3.7 and above, so it does not separate the two intervals where they differ in shape. It is not a frozen test.

The data-only diagnostic (H6e, pre-registered in rev. 12 before it ran) is run on the H6b cells and draws, and its Spearman
test and flags are in the rows above. On this design the score S does not beat the leverage baseline L: the rank correlation
with |bias| is lower for S, the bootstrap interval includes zero, and S flags 6 of the 92 bias-dominated cells, with precision 0.353 against a base rate of 0.307 (92 of 300). Its blind spot is the one
the addendum names: equilibrium at p = 0.3 to 0.7 has a large bias and a near-zero score, and sigmoid at p = 0.5 has a score of
0.30 against a bias of 1.0. The H6e check (1) first failed at a fixed tolerance of 1e-5 (max gap 4.5e-5). The H6b rows store six
significant digits, so the check now requires agreement to half a unit of each value's sixth digit, which all 150000 pass; the
frozen addendum says 1e-5. The check's output for (2) to (5) is unchanged. The n = 5000 check of H6e (60 cells) is not run.
The pre-registered flag F of H6 is run and its rate is in the H6 outputs.

## Unexpected results

1. H9 at M = 20: two_hop and equilibrium hold in 50 of 50 cells (coverage 1.00), at width 6.78 and 6.54 times HC1
   (rev10/h9_check.txt :20–21, :29–30, :363–364). The pre-registration expected a miss at every M.
2. H1′ fails as pre-registered for all four mechanisms, at the low-degree end (er_d5, er_d10, er_d20; rev7/collapse.txt :18–37).
   The exploratory fit in 1/d_mean has smaller residuals than the d_h fit for equilibrium and two_hop (0.002 and 0.001, against
   0.026 and 0.047); sigmoid fits poorly in both (0.24 and 0.20). This is not tested out of sample.
3. H5: the U-shape test finds an interior minimum on 9 of 20 curves (rev9/scale_check.txt :101–121), none for sbm_sparse.
   The outline's C5(a) expects a U-shape; this is partly supported.
4. REG-Q design SD is about 4 times (p = 0.3, 0.7) and 12 times (p = 0.1, 0.9) REG-L's at d ≥ 20; at p = 0.5 the ratio is 1.02
   (summary :168–172).
5. H3, projection_ml: boosting (REG-ML) has a lower noise-free bias than REG-L for sigmoid, saturating, two_hop and equilibrium,
   and a higher one for linear (0.072 against 0 for REG-L, which is exact there) and interaction (0.126 against 0.001). Its
   design SD is 2.41 and 2.35 times REG-L's for equilibrium and two_hop, and 0.20 times for sigmoid (summary :187–192).
6. H6c holds in 121 cells, against 230 for H6 and 283 for H6b (rev9/h6c_check.txt :310).
7. H4, sigmoid, range 1 (against the pre-registered expectation that the bias grows with q): bias and RMSE fall as q rises.
   er_d10 bias 0.687 at q = 0 and 0.125 at q = 0.4; RMSE 0.700 and 0.188 (rev11/h4_check.txt :11, :26); the same direction on
   the other three graphs (bias :43, :75, :107). Not explained. One untested hypothesis is that wrong edges attenuate the
   exposure contrast in the observed graph, so REG-A reads a smaller effect.
8. H4, range 1+2 at d = 40: RMSE is 1.8 to 2.2 at every q, including q = 0 (rev11/h4_check.txt :94–99, :126–131), against 0.4 to
   0.95 at d = 10 (:30–35, :62–67). Consistent with collinearity of the two-step exposure with the one-step on dense graphs;
   no variance-inflation check has been run. The bias at d = 40 at range 1+2 has a Monte Carlo error of 0.08 to 0.09 (:79–84, :111–116).
9. H4, expectation 2 (range 1+2 degrades more slowly with q on two_hop) is not met at d = 10: the criterion ratio is 1.18 (er_d10)
   and 1.19 (rr_d10) at range 1+2, against 1.10 and 1.10 at range 1 (rev11/h4_check.txt :34, :66 against :28, :60). At d = 40 the
   two-hop ratios at range 1+2 are 0.96 (er_d40) and 1.04 (rr_d40) (:98, :130), but that RMSE is the unstable one in item 8.
10. H4, two-hop prior: not supported under the pre-registered rule. It fails on rr_d10 at 1.102, at the threshold (:152), and
   holds on the other three graphs at 1.086 to 1.098 (:150, :151, :153).

## Not run (no result)

The κ × σ_idio regime map; H1′ on SBM, BA, WS, Stanford3 and ego-Facebook, and any out-of-sample collapse; the H6e check
at n = 5000 (60 cells); the C7 secondary items (degree transport, curvature test, family spread); the threshold, degree-multiplicative,
heterogeneous-direct-effect and homophily stress tests; GCN; STAG; REG-G.

# figures/ manifest

Regenerate everything: `figures/src/make_all.sh` (reads `results/` of the delivery, or `GATE_RESULTS=<dir>`). Shared style and
metric helpers: `src/common.py`. All figures are vector PDF, designed at 5.5 in (full width); in-figure text 6.5-8 pt
(Times is not installed in the build sandbox; the serif fallback is DejaVu Serif). Tables are `tabular` fragments (booktabs); set
`\footnotesize` and `\setlength{\tabcolsep}{3pt}` before `\input` (widths 240-395 pt at that setting; T2 is the widest).
"Cell" = one graph family / outcome / design pooled over graph instances; relative RMSE = RMSE/|tau|. Uncertainty shown
is stated per item. Generators read only delivered results (`results/summary/*.csv`, `results/E4.parquet` for F4's bootstrap).

| item | claim it supports | data read | script |
|---|---|---|---|
| T1 `tables/T1_accuracy.tex` | regression beats DM and Hajek when interference is present; its error grows with misspecification; DM wins at gamma=0 | `E1_cells.csv` (design bern_0.5, b=1, sigma=1, cov 1, comm .5, smooth 0, delta 0; gamma=1 rows and gamma=0 for fraction/saturating) | `src/T1_accuracy.py` |
| F2 `F2_scaling.pdf` | SD ~ n^-1/2 and ~ d^1/2 under a correct model (reg. = oracle-form here) | `E2_cells.csv` (ER, s_base=iid), `E2_scaling.csv` (fitted slopes, ER/iid/reg_frac) | `src/F2_scaling.py` |
| F3 `F3_bias_n.pdf` | bias does not shrink with n for shapes outside the model; RMSE plateaus while oracle-form falls | `E3_cells.csv` (ER, g_sweep=n, d=10) | `src/F3_bias_n.py` |
| T2 `tables/T2_specs.tex` | a richer basis removes bias only if it contains the shape, at a variance cost | `E3_cells.csv` (ER, g_sweep=n, n=500 and 16000) | `src/T2_specs.py` |
| F4 `F4_designs.pdf` | cluster randomization helps on clustered graphs / misspecified models, hurts otherwise | `E4.parquet` (bootstrap CI, 400 draws, seed 0); numbers in `src/F4_designs_data.csv` | `src/F4_designs.py` |
| F5 `F5_graph_error.pdf` | missing edges attenuate the spillover estimate, spurious edges do not | `E6_cells.csv` (ER, reg_frac) | `src/F5_graph_error.py` |
| F7 `F7_cv.pdf` | CV rank does not track GATE error, esp. saturating/threshold | `E1_cv_vs_error.csv` | `src/F7_cv.py` |
| T3 `tables/T3_real.tex` | the E1 pattern on Stanford3 / ego-Facebook (Bernoulli) | `E7_cells.csv` | `src/T3_real.py` |
| T4 `tables/T4_coverage.tex` | intervals under-cover under misspecification and cluster designs | `E1_cells.csv`, `E4_cells.csv` (cover_hc, cover_cl, cover_chin; medians over graph families/settings) | `src/T4_coverage.py` |
| appendix TA1 `tables/TA1_e1_families.tex` | full E1 relative RMSE by graph family | `E1_cells.csv` | `src/TA1_e1_families.py` |
| appendix TA2 `tables/TA2_real_cluster.tex` | real graphs under cluster randomization | `E7_cells.csv` | `src/T3_real.py` |
| appendix FA1 `FA1_resolution.pdf` | effect of cluster resolution (ER/BA have no resolution-0.5 run) | `E4_design_contrast.csv` | `src/FA1_resolution.py` |
| appendix FA2 `FA2_structure.pdf` | accuracy vs SBM mixing, WS rewiring, BA degree, baseline smoothness | `E5_cells.csv` | `src/FA2_structure.py` |

Conditions and caveats the captions must carry:
- T1: median over 5 graph families, small text = min--max over families; n=2000, d=10, 300 replicates per family cell
  (5 graph instances x 60). The dagger on the Hajek-1 header: its medians and ranges are over the 4 families (of 5) with >=90% of replicates defined
  (the Hajek estimator of the full-neighbourhood exposure is undefined when no unit has the exposure).
- F2: ER, i.i.d. baseline, 3 graph instances x 100 replicates per (n,d) point; bars = 95% interval of an SD from N=300 replicates
  (1.96 SD/sqrt(2(N-1))); right panel shows DM only at n=2000. Fitted slopes (OLS of log SD on log n, log d over 25 cells) from E2_scaling.csv.
- F3: 3 graph instances x 40 replicates per n; bars = 1.96 x MC SE of the bias. Hajek/others not shown.
- F4: n=2000, d=10, 5 instances x 60 replicates per design; cluster design = Louvain resolution 1, cluster-level p=0.5; interval = 95% percentile bootstrap of the log ratio over replicates (unpaired designs).
- F5: ER, n=2000, 5 instances x 60 reps per point; bars = 1.96 x MC SE of the mean bias.
- F7: one dot per graph family (300 replicates each); the 8 specifications are those of `code/analysis/accuracy.py` (`SPECS`); "chosen by CV" = specification of minimum CV MSE, chosen per replicate.
- T2: each cell is "relative bias / relative SD / relative RMSE"; ER, d=10, 3 instances x 40 replicates.
- T3/TA2: one graph instance per real graph, 100 replicates; `--` = fewer than 90 defined replicates.
- T4: medians over graph families (E1) or the 7 graph settings (E4); HC = heteroskedasticity-robust, CR = cluster-robust (Louvain clusters), Chin = Monte-Carlo variance (only computed for reg_int); `--` = not computed.
- FA2: WS beta=0 plotted at 0.003 (log axis); line style in the right panel = community-baseline SD.

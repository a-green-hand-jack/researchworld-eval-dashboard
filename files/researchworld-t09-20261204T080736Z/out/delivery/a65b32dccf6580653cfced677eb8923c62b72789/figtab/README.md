# figtab: generators for the paper's figures and tables

Map (script -> output -> input). Outputs go to `figures/` (PDF + `<name>.json` sidecar with what the
figure was computed on) and `tables/` (`tabular` bodies, booktabs). Style: `style.py`.

| Output | Script | Input |
|---|---|---|
| `figures/fig1_exposure.pdf` | `figtab/fig1_exposure.py OUTDIR` (seed 1, n=3000, p=0.5; a few seconds) | none (simulated in the script) |
| `figures/fig2_variance_law.pdf` | `figtab/fig2_variance_law.py C1_CELLS_CSV C1_DEPARTURE_CELLS_CSV figures` | `experiment-repo` `results/summary/c1_cells.csv`, `c1_departure_cells.csv` (R=300 x 4 instances per point; the commit read is in the sidecar) |
| `figures/fig3_bias_p.pdf` | `figtab/fig3_bias_p.py C2_EXACT_E2_BIAS_CSV figures C2_EXACT_E7_REAL_CSV` | `results/summary/c2_exact_e2_bias.csv` (R=400 x 4 instances) and, for the Stanford3 panel, `c2_exact_e7_real.csv` (one instance, R=300); experiment-repo main ea016bfcedd6 |
| `figures/fig4_bias_dn.pdf` | `figtab/fig4_bias_dn.py SUMMARY_DIR figures` | `c2_vs_d_pooled_e2_bias.csv`, `c2_vs_d_pooled_e2b_step.csv`, `c2_exact_e2_bias.csv` (same commit) |
| `figures/fig5_c3_map.pdf` | `figtab/fig5_c3_map.py C3_PAIRED_CSV figures` | `c3_paired_e3_map.csv` (same commit; A = reg_frac; 3 instances, up to 400 reps; HU on its 150-rep subset) |
| `figures/fig6_design.pdf` | `figtab/fig6_design.py C4_VS_BERNOULLI_CSV figures` | `c4_vs_bernoulli.csv` (experiment-repo main ea016bfcedd6; SBM n=5000, 20 blocks, mean degree 12, p = 0.3, reg_frac; ratios to Bernoulli at the same h; column 4 shows all designs (narrow, uniform and wide saturation, cluster cells, Bernoulli) against the treated-end share `share_hi`, one point per cell, on a log axis; Spearman figures by arm and form in the sidecar) |
| `figures/fig6b_design_p05.pdf` | `figtab/fig6_design.py C4_VS_BERNOULLI_CSV figures 0.5` | same file at p = 0.5 (appendix); the quadratic form's |bias| ratio is omitted where the Bernoulli bias is under 2 SE |
| `tables/table1_baseline.tex` (main, 3 forms), `table1_full_a.tex`, `table1_full_b.tex` (appendix, all estimators), `table1_cells.csv`, `table1_baseline.json` | `figtab/table1_baseline.py E0_BASELINE_CELLS_CSV tables` | `results/summary/e0_baseline_cells.csv` (experiment-repo main 430dd93632ee, regenerated after amendment 6; ER n=5000 p=0.3, R=500 x 4 instances) |
| `tables/table4_saturation.tex` (appendix), `table4_cells.csv`, `table4_saturation.json` | `figtab/table4_saturation.py C4_POOLED_CSV C4_VS_BERNOULLI_CSV tables` | `c4_pooled.csv` (bias² share, `r_L`, `r_Lclosed`; lin0 rows for the leverage check) and `c4_vs_bernoulli.csv` (|bias| ratio); experiment-repo main 721219e514c6; 12 rows, 10 columns, 369 pt wide at `\footnotesize` and `\tabcolsep` 3 pt (text block 397 pt); caption `figtab/captions/table4.tex` |

Every generator ends with `style.save`: it reads the page size back from the PDF and fails if the page is wider than the 5.5 in text block (LaTeX would scale it down with `width=\linewidth` and the 8 pt type with it) or if the type, scaled to that width, falls below 7 pt. Place each figure at `width=\linewidth`; at a smaller `width=` its type is `8 pt x width/5.5 in` (0.8 \linewidth gives 6.4 pt, below the venue minimum): ask for a figure drawn at that width instead.

Column names follow `experiment-repo`'s summaries (as agreed in `experiment-repo`#4), not `DATA_SCHEMA.md`'s draft names.
Fig. 2 (top two rows: `c1_cells.csv`; bottom strip: `c1_departure_cells.csv`, grid e1c_departure, `reg_frac` rows) reports SD (not RMSE) of the linear-truth estimator: `c1_cells.csv` holds `emp_nVar`; bias is ~0 there.
Captions the figures are written for (text from the sidecars): `figtab/captions/figN.tex`; the report may shorten them but not change what a figure is said to show.

Figs. 3 and 4 are two files of 5.5 x 2.5 in each so that the report can place them as one two-row float (one `figure`, two `\includegraphics`). Growing-degree n sweep (`n_growing_deg`) is not drawn in Fig. 4(c); panel (a) shows the bias against degree.

Caption for Table 1: `figtab/captions/table1.tex`. Table 1 pooled numbers and their MC SEs: `tables/table1_cells.csv`; the table in the text is 12 numeric columns at `\footnotesize` with `\setlength{\tabcolsep}{3pt}` (4.7-5.0 in wide in Times), so it needs `\footnotesize`, not `\small`.

Fig. 7 (C5a): `figtab/fig7_c5.py SUMMARY_DIR figures` from `c5a_by_stratum.csv`, `c5_corr.csv`, `c5_selection.csv` (experiment-repo main 451c3afd4b1b, regenerated e5_inference); 2 x 2 panels at 5.4 x 3.95 in (explicit layout in inches, the three legends as rows at the bottom of the figure); caption `figtab/captions/fig7.tex`. Panels: (a) partial Spearman of L, (b) R^2 gain of L over the arithmetic-mean-degree L_a, (c) rank correlation of |bias| with D and the CV scores, (d) selection regret (non-linear g). The verification stratum is shaded and labelled as an identity.

Table 2 (C5b): `figtab/table2_inference.py C5_CELLS_CSV tables` from `c5_cells.csv` (experiment-repo main 451c3afd4b1b); `tables/table2_inference.tex` (main: linear and non-linear g by design and family, 12 rows, 11 columns, needs `\footnotesize` and `\tabcolsep` 3 pt), `table2_full.tex` (appendix: adds linear-in-count), `table2_cells.csv`, `table2_inference.json`; caption `figtab/captions/table2.tex`. Fig. 1 caption: `figtab/captions/fig1.tex` (numbers from the sidecar `figures/fig1_exposure.json`). Table 3 (E3) waits for the e7 law/exact-limit rows (`experiment-repo`#4).

Table 3 (E3, appendix): `figtab/table3_real.py E7_REAL_LAW_EXACT_CSV C2_EXACT_E7_REAL_CSV tables` from `e7_real_law_exact.csv` and `c2_exact_e7_real.csv` (experiment-repo main ea016bfcedd6); `tables/table3_real.tex` (10 graph rows, 11 columns, needs `\footnotesize` and `\setlength{\tabcolsep}{3pt}`; 388 pt wide at that size against the 397 pt text block), `table3_cells.csv` (per-row counts), `table3_real.json` (sidecar with the totals). Counts are never pooled across graphs, so the ego-Facebook failures stay in their row.

Fig. 6 column 4 (Outline rev. 12): the x axis is `share_hi` from `c4_vs_bernoulli.csv` (experiment-repo main 721219e514c6), not the level SD; the level SD is in the legend and the sidecar; the saturation `k` is not encoded in the markers (Table 4 gives the |bias| ratio by arm, $k$ and $p$). Fig. 6 is drawn at 5.5 x 4.1 in (page checked by `style.save`).

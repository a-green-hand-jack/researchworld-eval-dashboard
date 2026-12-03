# Figures and tables

One script per figure/table; each reads only canonical result files of `experiment-repo` (layout agreed in
experiment-repo#3) and writes the PDF/TeX plus a caption sidecar `.md` (proposed caption, what to see, numbers the
text may quote with their result rows). All results used are `final`, `corrected` (gap_attribution.csv) or labelled `post hoc` in the results README (the four-term, learning-curve, F_cv and c-vs-r files, all marked as such in their captions); `PROVENANCE.json` (in `figures/` and `tables/`)
records the results README hash, results git head and run info.

| Item | Script (`figures/`) | Reads (`results/`) | Placement |
|---|---|---|---|
| Fig 1 setup schematic | `fig1_setup.py` | nothing | main |
| Fig 2 law, synthetic | `fig2_law_synth.py` | `law_pred_synthetic.csv`, `kstar_synthetic.csv` | main |
| Fig 3 law, real (per-benchmark realized vs predicted, MTEB \| MMLU side by side) | `fig3_law_real.py` | `curve.csv`, `law_pred.csv`, `kstar.csv` | main (5.5 x 2.3 in) |
| Fig A4 four-term attribution, shares of the simulated error (post hoc) | `figA4_fourterm.py` | `fourterm_terms.csv` | appendix (5.5 x 2.1 in) |
| Fig 4 selection x inference | `fig4_selinf.py` (`--matrix helm_mmlu` for appendix) | `curve.csv`, `kstar.csv` | main |
| Fig 5 conditions | `fig5_conditions.py` | `conditions.csv` | main (5.5 x 4.0 in) |
| Fig A3 coverage | `fig5_conditions.py` (second output) | `coverage.csv` | appendix (5.5 x 2.0 in) |
| Fig A1 mean vs median | `figA1_influence.py` | `influence.csv`, `kstar.csv` | appendix |
| Fig A5 estimation term vs r / M-tilde (post hoc) | `figA5_estimation.py` | `c_vs_r_over_Mtilde.csv`, `c_kappa_fit.csv` | appendix (3.4 x 2.2 in) |
| Fig A2 law real, aggregate | `fig3_law_real.py --panels aggregate` | as Fig 3 | appendix (half width) |
| Tab 1 matrix profile | `tab1_profile.py` | `profile.csv` | appendix |
| Tab 2 k* predicted vs realized against the pre-declared floor F_hist (E(kmax)/F_hist column; realized k* not reached in all 24 cells) | `tab2_kstar.py` | `kstar.csv` | main |
| Tab 2b same against the post hoc floor F_cv (F_cv/F_hist column; F_cal dropped) | `tab2_kstar.py` (second output `tab2b_kstar_fcv.tex`) | `kstar.csv`, `kstar_fcv.csv` | appendix |
| Tab 6 history-only floor-free k_q, q = .5-.8, eight matrices (post hoc) | `tab6_kq.py` | `kcv_real_kq.csv`, `kcv_sim_coverage.csv` | main |
| Tab A8 language-model matrices: greedy A vs random k-cells, ridge - PPCA at k = 3, law-ratio cells with controls (post hoc) | `tab8_llm.py` | `llm/claims.csv`, `llm/paired.csv`, `llm/law_ratio.csv` | appendix |
| Tab A6 k* against F_cv, complete-rows variant (post hoc) | `tab2_kstar.py` (second output `tab2_kstar_fcv_complete.tex`) | `kstar_fcv.csv` | appendix |
| Tab A7 history-size learning curve, extrapolated intercepts (post hoc) | `tab7_learning.py` | `learning_curve_fit.csv` | appendix |
| Tab 3 claimed contrasts + k-cell counts | `tab3_decomp.py` | `paired.csv`, `claims.csv`, `decomposition*.csv` | main (contrasts); variance shares in appendix (`tab3_decomp_shares*.tex`) |
| Tab 4 conditions (error / F_hist, k = 3, 5, 10) | `tab4_conditions.py` | `conditions.csv` | appendix; no k* columns: `conditions_kstar.csv` is the random-selection slice, the error columns are greedy A |
| Tab A5 every selection x inference arm | `tab5_factorial.py` | `curve.csv`, `paired.csv` | appendix |

Not made: appendix summaries of adaptivity, cost-aware, extra arms, flags (H6), stability; they have no claim in the
outline yet.

Usage: `python3 -I figures/make_all.py <results_dir>` rebuilds everything (`<results_dir>` = experiment-repo's
`results/`). Each script refuses inputs whose status in `results/README.md` is not `final`, `corrected` or `post hoc` (`--preliminary` stamps the
output PRELIMINARY; never delivered). Style (width, minimum type size, palette): `style.py` (`WIDTH_IN` = 5.5,
`MIN_PT` = 7: NeurIPS 2026 values from venue-repo#3). No Type 3 fonts (`pdffonts`), smallest text in the PDFs 7.0 pt
(log-axis labels are plain numbers, labels write F_hist as F, so no mathtext script falls below 7 pt). Figures are
written at the width the document places them at: include without scaling.

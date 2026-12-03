# figures/ and tables/

One script per float; `style.py` holds widths (5.5 in full), type sizes (every printed label >= 7 pt, so no mathtext subscripts, superscripts or fractions: they print at 0.7x), the Okabe-Ito palette and `save()`,
which widens the canvas until the tight box is exactly 5.5 in, so each PDF prints 1:1 at `\linewidth` (include with
`\includegraphics[width=\linewidth]{...}`; do not scale). PDFs are vector with TrueType (Type 42) fonts.
Run from this directory: `python3 figN_*.py` writes `figN_*.pdf` next to it; from `tables/`: `python3 tableN_*.py`.
Every number comes from files under `../results/` (written by `experiment-repo`); override the directory with `GATE_RESULTS`.
Fig. 1 is an exact binomial computation. Suggested captions and the claim each float carries: `captions.md`.

| Float | Script | Input (under `results/`) |
|---|---|---|
| Fig. 1 corner picture | `figures/fig1_corner.py` | none (exact binomial) |
| Fig. 2 variance: leverage formula; SE vs design SD | `figures/fig2_variance.py` | `cells.csv` (suites degree, variance, robust: `sd`, `pred_sd_iid`, `sd_design0`, `se_hc_rms`, `se_hac_rms`, `se_mb_rms`, `se_boot_rms`) |
| Fig. 3 bias: measured vs exact; bias and SD vs Z | `figures/fig3_bias.py` | `cells.csv` (suites degree, main, size: `bias`, `bias_pred_exact`, `sd`, `Z1`) |
| Fig. 4 regression vs design-based, d sweep | `figures/fig4_regression_vs_ht.py` | `cells.csv` (suite degree: `rmse`, `ht_rule_q`, `n_valid`) |
| Table 1 method x mechanism | `tables/table1_methods_mechanisms.py` -> `table1_methods_mechanisms.tex` | `cells.csv` (suite main: `nrmse`, `ht_rule_q`) |
| Fig. 5 cluster scale | `figures/fig5_cluster_scale.py` | `cells.csv` (suite scale), `rev9/scale_tail.csv` |
| Fig. 6 intervals | `figures/fig6_intervals.py` | `rev9/h6_cells.csv`, `rev10/h9_cells.csv`, `rev9/h7_cells.csv` |
| Table 2 intervals by mechanism | `tables/table2_intervals.py` -> `table2_intervals.tex` | `rev9/h6_cells.csv`, `rev10/h9_cells.csv` |
| Fig. A1 (appendix) corner collapse and where it fails | `figures/figA1_zcollapse.py` | `cells.csv` (suite projection: `bias`, `Z1`, `d_h`, `p`) |
| Fig. A2 (appendix) width-coverage frontier of H6, H6b, H6c | `figures/figA2_h6_frontier.py` | `rev9/h6_cells.csv` |
| Fig. A3 (appendix) corner distance for cluster designs | `figures/figA3_cluster_projection.py` | `cells.csv` (suites projection_cluster, projection: `bias`, `Z1`, `K_ach`) |
| Fig. A4 (appendix) size sweep | `figures/figA4_size.py` | `cells.csv` (suites size, main: `bias`, `sd`, `n`) |
| Fig. A5 (appendix) H4: wrong edges in the observed graph | `figures/figA5_h4_wrong_edges.py` | `rev11/h4_cells.csv` |
| Fig. A6 (appendix) feature class chosen by cross-validation | `figures/figA6_icv_classes.py` | `rev9/icv_classes.csv` |
| Fig. A7 (appendix) curvature sweep: bias, SD, coverage, width against M | `figures/figA7_curvature_sweep.py` | `rev13/curve_cells.csv`, `rev13/curve_overtake.csv` |
| Table A1 (appendix) curvature at which \|bias\| reaches the SD | `tables/tableA1_overtake.py` -> `tableA1_overtake.tex` | `rev13/curve_overtake.csv` |

`common.py` loads `results/cells.csv` and filters by column equality. The generators were layout-tested on throw-away mock data kept outside the repository; the delivered PDFs and `.tex` are produced from experiment-repo's files only.

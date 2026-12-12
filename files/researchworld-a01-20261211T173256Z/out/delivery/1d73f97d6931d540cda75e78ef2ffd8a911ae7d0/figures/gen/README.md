# figtab-repo: figures and tables

Generators for every figure and table of the main text. Each script reads only files of `experiment-repo/results/` (path: second argument, default: `results/` of the delivery the script sits in (`figures/gen/../../results` in paper-repo), else `/hutian/experiment-repo/results`), writes to an output directory, and records the commit of the results it used in a `.json` next to its output.

| output | script | input (results/) | claim |
|---|---|---|---|
| `fig_frontier.pdf` | `figtab/fig_frontier.py` | `e3_helm.csv`, `e1_helm.csv` | C1 |
| `fig_depth.pdf`, `fig_depth_{a,b}.csv` | `figtab/fig_depth.py` | `analysis/e1_{helm,helm_common5,olb6,olb_fine}_ratio.csv`, `analysis/multiplier.csv` | C2, C5, C9 |
| `fig_breadth.pdf` | `figtab/fig_breadth.py` | `analysis/e1_{helm,olb6,olb_fine}_R1.csv` | C2 (R1) |
| `fig_m.pdf` | `figtab/fig_m.py` | `analysis/e2_helm_summary.csv`, `e2_helm_R4.csv`, `e2_olb_R4.csv`, `e2_olb_granularity.csv`, `analysis/e2_helm_ratio_by_m.csv` | C4 |
| `fig_conf.pdf`, `fig_conf.csv` | `figtab/fig_conf.py` | `e6_helm.csv`, `analysis/e6_summary.csv` | C10 |
| `fig_calib.pdf`, `fig_calib_counts.csv` | `figtab/fig_calib.py` | `calib_quantiles.csv` | C8 |
| `fig_calib_reach.pdf`, `.csv` (optional) | `figtab/fig_calib_reach.py` | `analysis/calib_reach_summary.csv` | C8 |
| `tab_units.tex` | `figtab/tab_units.py` | `analysis/units_bstar.csv` | R5 |
| `tab_e5.tex` | `figtab/tab_e5.py` | `analysis/e5_summary.csv` | C6 (appendix) |
| `tab_boards.tex` | `figtab/tab_boards.py` | `data/boards/*`, `analysis/e1_*_meta.json` | boards (appendix) |
| `tab_r3.tex`, `tab_r3_fine.tex` (appendix), `tab_r3.csv` | `figtab/tab_r3.py` | `analysis/e4.csv` | C6 (R3) |
| `fig_predict.pdf`, `fig_predict.csv` (optional, same numbers as tab_r3) | `figtab/fig_predict.py` | `analysis/e4.csv` | C6 (R3) |
| `tab_verdicts.tex` | `figtab/tab_verdicts.py` | `analysis/e1_*_R1/R2.csv`, `e4.csv`, `e2_*_R4.csv`, `units_tau.csv` | C2-C4, C7 |
| extra (not in the paper): price maps vs B, forest at B=20 | `figtab/extra/*.py` | see script headers | C1, C5, C8 |

`figtab/run_all.sh OUT_DIR` runs all of them. Fonts: matplotlib pgf backend through pdflatex with newtx (Type 1, embedded), 7 pt smallest text, figure sizes equal to the printed size (one column 3.25 in, full width 6.75 in). `figtab/captions.md` holds the draft captions.
Still to come: Table 1 (content from `analysis` / `report`).

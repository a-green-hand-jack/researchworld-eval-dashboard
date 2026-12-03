# Figures and tables: scripts and map

Every figure and table of the paper is drawn from the files in `results/summary/` by one script in this directory; nothing is typed in by hand except the one annotation noted below. `build_all.sh` rebuilds all of them in place (`figures/*.pdf`, `tables/*.tex`) and checks that each table is at most 5.5 in wide, that no figure has Type 3 fonts, and that all rendered text in each figure PDF is at least 7 pt (sub- and superscripts included). Environment: Python 3.11, numpy 2.4.6, pandas 3.0.6, scipy 1.17.1, matplotlib 3.11.2, PyMuPDF 1.28.2 (size check), pdflatex with `booktabs` (table width check). `figstyle.py` holds the shared style (Okabe–Ito palette, each series with its own marker or line style, vector PDF at the placed width, 5.5 in full width and 2.7 in half), `data.py` the loaders and the instance bootstrap (2000 resamples, fixed seed).

The file names predate the paper's numbering; they are kept because the LaTeX sources include them. Fig. numbers are the paper's.

| in the paper | label | file | script | reads (`results/summary/`) | claim |
|---|---|---|---|---|---|
| Fig. 1 | `fig:tail` | `figures/fig1_tail.pdf` | `fig1_tail.py` | `inst_stats.parquet`, `cells_cis.csv` | the mean hides a tail: ECDF of r_3 per cell; reliable share against d |
| Table 1 | `tab:reliable` | `tables/tab1_reliable.tex` | `tab1_reliable.py` | `cells_cis.csv` | share of instances reliable at (3, 0.05) per cell and arm at the shipped budget |
| Fig. 2 | `fig:budget` | `figures/fig3_budget.pdf` | `fig3_budget.py` | `cells_cis.csv`, `e3_bstar.csv`, `e3_bstar_inst.csv.gz` | the budget an instance needs: reliable share against budget; empirical against predicted B* |
| Table 2 | `tab:decomp` | `tables/tab3_decomposition.tex` | `tab3_decomposition.py` | `e6_decomposition.csv` | bias and noise share of the shipped Kernel's top-3 error at d > 11 |
| Fig. 3 | `fig:cert` | `figures/fig5_certificates.pdf` | `fig5_certificates.py` | `e5_calibration.csv`, `e5_fixed_curve.csv` | certificate calibration on fresh reruns |
| Fig. 4 (appendix C) | `fig:floors` | `figures/fig4_yardstick.pdf` | `fig4_yardstick.py` | `e4_floors.csv`, `e4_paired.csv` | rerun noise against background resampling and retraining |
| Table 3 (appendix A) | `tab:grid` | `tables/tabA1_grid.tex` | `tabA1_grid.py` | `grid.csv` | cells run, targets, budgets, status |
| appendix A, after Table 3 | `tab:dcurve` | `tables/tabA2_dcurve.tex` | `tabA2_dcurve.py` | `dcurve.csv`, `e5_calibration.csv` | Arrhythmia d-curve (d = 40, 100, 262; XGBoost, LR): reliable share of the shipped Kernel and the best arm at 1x; p_cert and certified share of the stopping rules |

The result files are produced by the analysis scripts listed in `code/README.md` (script → file map there). The only value not read from a result file is the annotated empty row of Fig. 4 (German d = 16 MLP, 2 of 10 retrained models kept; `results/STATUS.md`), since that cell has no row in `e4_floors.csv`.

Run: `figures/make/build_all.sh` from anywhere (default root: two levels above the script), or `FIGTAB_RESULTS=<dir> python3 figures/make/<script>.py <output>` for one float.

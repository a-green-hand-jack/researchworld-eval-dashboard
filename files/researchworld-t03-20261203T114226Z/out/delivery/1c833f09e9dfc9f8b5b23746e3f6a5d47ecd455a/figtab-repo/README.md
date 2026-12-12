# figtab-repo

Generators for the paper's figures and tables. Each script reads result files published by `experiment-repo`
(`analysis/results/`, dictionary in `COLUMNS.md` there), computes no statistic, and writes a PDF figure or a LaTeX table
to `figures/`. What each artefact shows and covers is in `figures/README.md`.

| Script | Writes | Reads |
|---|---|---|
| `figtab.fig1_cellmap` | `fig1_cellmap.pdf` | cells.csv |
| `figtab.fig2_budget` | `fig2_budget.pdf` | cells.csv (grid) |
| `figtab.fig3_margin` | `fig3_margin.pdf` | margin_curve.csv, margin_crossing.csv |
| `figtab.fig4_scaling` | `fig4_scaling.pdf` | scaling.csv |
| `figtab.fig_redrawn` | `fig_redrawn.pdf` | redraw_vs_fixed.csv |
| `figtab.tab_verdicts` | `tab1_counts.tex`, `tab1_cells.tex` | cells.csv, sweep.csv |
| `figtab.tab_budget` | `tab2a_budget.tex`, `tab2b_equal.tex`, `tabA_budget_cells`, `tabA_equal_cells`, `tabA_dtrend`, `tabA_dtrend_rule` | budget_needed, equal_compute, dtrend, dtrend_rule |
| `figtab.tab_scope` | `tab3a_testbeds.tex`, `tab3b_redrawn.tex`, `tab3c_calibration_cells.tex`, `tabA_redrawn_cells`, `tabA_secondary`, `tabA_models` | cells, redraw_vs_fixed, models |

Run: `python -m figtab.<fig script> RESULTS_DIR figures/<name>.pdf`; `python -m figtab.<tab script> RESULTS_DIR figures`.
`figtab/style.py` holds width (5.5 in, NeurIPS 2026 text block), type size (8 pt, floor 7 pt) and palette, from venue-repo#2;
`check_text_sizes` fails a figure with text below the floor and `save` fails a PDF wider than the text block.
Each output records its input files' sha256 and the experiment-repo commit (PDF Subject / first line of the .tex).
Tables are bare `tabular`s (the paper wraps them in `\footnotesize` and a float); `longtable` where marked.
`tests/make_fixture.py` writes SYNTHETIC data in the documented schema to a scratch directory for testing the code; it is
never delivered and its numbers mean nothing.

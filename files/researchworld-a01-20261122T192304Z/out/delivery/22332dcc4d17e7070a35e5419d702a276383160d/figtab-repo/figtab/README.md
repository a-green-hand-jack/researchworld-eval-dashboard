# Figure and table generators

Everything in `figures/*.pdf` and `tables/*.tex` is produced by the scripts in this directory from the files in `results/`; nothing is typed by hand. Each output has a `<name>.provenance.json` (script, input files with their sha256, options); each table ends with a `% source:` line.

**Rebuild all** (from the root of the delivery, python3 with numpy, pandas, matplotlib; about a minute):

    sh figures/code/build_all.sh results .

(`build_all.sh RESULTS_DIR OUT_ROOT` writes to `OUT_ROOT/figures` and `OUT_ROOT/tables`; an output elsewhere leaves the delivered files untouched.) Sizes (text width 5.5 in, figure text >= 7 pt, table text >= 8 pt) are in `venue.json`; every figure is saved at exactly the text width, so the type is never rescaled in the paper.

| output | script (options) | inputs in `results/` |
|---|---|---|
| `fig1_teaser.pdf` | `make_fig1.py` | `frontier.csv` |
| `fig2_price.pdf` | `make_fig2.py` | `price.csv` |
| `figA_price_depth.pdf` | `make_fig2.py --layout appendix` | `price.csv` |
| `fig3_meffect.pdf` | `make_fig3.py` | `m_effect_curve.csv`, `m_effect_fit.csv` |
| `fig4_pairs.pdf` | `make_fig4.py` (B=10, depth) | `paired.csv` |
| `figA_pairs_breadth.pdf` | `make_fig4.py --metric breadth --name figA_pairs_breadth` | `paired.csv` |
| `figA_pairs_depth_ceiling.pdf` | `make_fig4.py --B 100 --name figA_pairs_depth_ceiling` | `paired.csv` |
| `fig5_gap_calibration.pdf` | `make_fig5.py` | `calibration_summary.csv`, `predictors.csv` |
| `table2_boards.tex` | `make_tables.py` | `boards.csv` |
| `table3_verdicts.tex` | `make_tables.py` | `verdicts.csv` |
| `tableA_verdicts_full.tex` | `make_tables.py` | `verdicts.csv`, `r1_detail.csv`, `r2_ci.csv` |
| `tableA_r1_grid.tex` | `make_tables.py` | `verdicts.csv`, `r1_detail.csv` |
| `tableA_r1_detail.tex` | `make_tables.py` | `r1_detail.csv` |
| `tableA_nsub.tex` | `make_tables.py` | `nsub_r1.csv` |
| `tableA_meffect.tex` | `make_tables.py` | `m_effect_fit.csv` |
| `tableA_price.tex` | `make_tables.py` | `price.csv`, `headline.json` |
| `tableA_gap_predictor.tex` | `make_tables.py` | `verdicts.csv` |
| `tableA_units.tex` | `make_tables.py` | `units.csv` |

Files: `common.py` (loading, saving at the text width, provenance), `style.py` (fonts, one fixed colour/marker/dash per rule), `venue.json`. `make_tables.py` writes all tables in one run. `figures/CAPTIONS.md` has the suggested captions.

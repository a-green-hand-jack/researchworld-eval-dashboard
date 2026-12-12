# figtab-repo: figures and tables

`figures/style.py` holds the venue width, minimum type size and palette (one place to change).
Each figure/table has one script `figures/<id>_*.py` that reads canonical result files from
`experiment-repo` (path and hash recorded beside the output) and writes `out/<id>.pdf`.

| ID | Script | Inputs | Status |
|----|--------|--------|--------|
| F1 setup schematic | `fig1_setup.py` | none | drawn |
| F2 error vs k | `fig2_errcurve.py` | curves, reference, kstar | both sources drawn and delivered |
| F3 selector x predictor | `fig3_selector_predictor.py` | curves, selector_diffs | both sources delivered |
| T1 condition table | `tab1_conditions.py` | conditions | first grid, both sources |
| T2 history/score conditions | `tab2_history.py` | curves, cond_curves, cond_h4, cond_kstar, kstar | both sources, all six conditions |
| T3 k* by selector and reference | `tab3_kstar.py` | kstar | both sources |
| T4 design vs predictor (appendix; the main text states the result) | `tab4_design_vs_predictor.py` | symmetry | delivered |
| T5a fixed predictor, T5b co-design (appendix) | `tab5_fixed_codesign.py` | symmetry, ridge_fallback, codesign | delivered |
| F4 synthetic | `fig4_synth.py` | synth_* | delivered |
| F5 calibration | `fig5_calibration.py` | calibration | both sources delivered (decision.csv complete for both) |

Run: `python3 figures/fig1_setup.py out`.


## Status (2026-11-25, later)
Delivered to `paper-repo` `dev` (89991e4): F1-F5 (both sources where per-source), A1, T1-T3, T4, T5a, T5b; F2/F3/F5 are 2.0/2.2/2.1 in high. Heights, widths and sizes are set in each script and `style.py`.

Pending: nothing requested; regenerate with `sh figures/make_all.sh <paper-repo>/results out` if a results file changes. Not requested and not drawn: appendix figures for adaptive/category/noise-floor/stability.

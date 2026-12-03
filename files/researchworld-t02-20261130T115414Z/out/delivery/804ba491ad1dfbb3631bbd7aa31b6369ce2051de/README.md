# Delivery: how model size sets the delay of grokking

This repository holds the paper (`paper/`), the code that produced its results (`code/`), the per-run records and tables (`results/`), the figures and tables built from them (`figures/`, `tables/`), the bibliography (`bib/`) and the venue template (`template/`). `REPRODUCE.md` says how to rerun the experiments and what each analysis script writes; this file maps the paper to the scripts.

## Rebuilding the paper from the records
Run from the repository root, in this order:

1. `python3 -I paper/gen_numbers.py` reads `results/` and writes `paper/numbers.tex`. Every number quoted in the text, in the abstract and in the window table (Table 1) is a `\num{key}` from this file; a key without a value prints as `??` in the PDF.
2. `python3 -m figures.gen.<module> --out figures/<name>.pdf` for each figure (commands and options in `figures/README.md`) and `python3 -m figures.gen.tables --outdir tables` for the tables.
3. `cd paper && TEXINPUTS=../template//: BIBINPUTS=../bib//: BSTINPUTS=../template//: latexmk -pdf main.tex` writes `paper/main.pdf` (run it twice after a change of citations).

## Paper item → file → script
| item in the paper | delivered file | script |
|---|---|---|
| Fig. 1, delay against width | `figures/fig1_delay_vs_width.pdf` | `figures/gen/fig1_delay_vs_width.py` |
| Fig. 2, time scale or size (μP-like, init scale, learning-rate arm) | `figures/fig2_confound_controls.pdf` | `figures/gen/fig2_confound_controls.py` |
| Fig. 3, regime and capacity | `figures/fig5_regime_capacity.pdf` | `figures/gen/fig5_regime_capacity.py` |
| Fig. 4, norm | `figures/fig3_norm_state.pdf` | `figures/gen/fig3_norm_state.py` |
| Fig. 5, interventions | `figures/fig4_interventions.pdf` | `figures/gen/fig4_interventions.py` |
| Table 1, window dependence of the width law | `paper/results.tex` (typeset), numbers in `paper/numbers.tex` | `paper/gen_numbers.py` |
| Table 2, committed predictions and verdicts | `tables/table1_main.tex` | `figures/gen/tables.py` |
| Appendix D, full scorecard | `tables/table1_scorecard.tex` | `figures/gen/tables.py` |
| Appendix C, noise-pilot figure | `figures/app_seed_noise.pdf` | `figures/gen/app_noise_reference.py` |
| every number in the text | `paper/numbers.tex` | `paper/gen_numbers.py` |
| `results/*.csv`, `results/summary/*.csv` | those files | `code/analysis/` (table in `REPRODUCE.md` §7) |
| `results/runs.csv` (one row per run) | that file | `code/analysis/export.py` |
| the runs | `results/raw/` | `code/grokscale/run.py` on the lists of `code/specs/` |

Each figure also writes a `.numbers.json` next to the PDF with the values it draws. Appendix A (prior work) and Appendix B (committed predictions) are text; the predictions file with its amendments is in `predictions/`.

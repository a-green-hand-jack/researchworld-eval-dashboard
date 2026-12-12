# Paper repository

How many benchmarks do you need to run? The paper is in `paper/` (LaTeX source `paper/main.tex`, NeurIPS 2026 template in `venue/`); the code, the extracted score tables and the experiment records are in `code/`; figures and tables are in `figures/` and `tables/`.

## Layout

| path | content |
|---|---|
| `paper/` | LaTeX source: `main.tex`, `sections/`, `checklist.tex`, `refs.bib`, `macros.tex` |
| `venue/` | NeurIPS 2026 style file, blank checklist and the venue requirements |
| `code/` | library (`src/`), experiment drivers and aggregators (`experiments/`), data extraction (`data/`), aggregated results (`results/agg/`) and their logs, pre-registration with amendments, deviations, data notes, command table. Start with `code/README.md` (environment, data steps, seeds, commands, run times) |
| `figures/`, `tables/` | the delivered figures (vector PDF) and tables (`tabular` fragments) with `figures/README.md`, the map from each display to the CSVs it reads, and the scripts that draw them |

## Build

`cd paper && TEXINPUTS=../venue//: BIBINPUTS=.: latexmk -pdf main.tex` (TeX Live 2022, no network). The output is `paper/main.pdf`.

## Reproducing the results

1. Environment and data: `code/README.md` (Python 3.11.2, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0, scikit-learn 1.9.1, CPU only; MTEB results pinned at commit `6dabbcc68c28ea5f180ce7df79347b3ca9cc6383`; versions of the other boards in `code/DATA.md`).
2. Experiments: commands, seeds and run times per experiment in `code/README.md` and `code/REPRODUCE.md`; they write per-split files and the aggregates in `code/results/agg/`. The study used 661,302 CPU-seconds (about 184 CPU-hours) on a shared host, reruns and failed runs included.
3. Displays: `python3 figures/scripts/<name>.py` for each figure and `python3 figures/scripts/tables.py` for all tables (they read `code/results/agg/*.csv`; set `EXP_DIR` to move it).
4. The numbers in the text are read from the same CSVs; `code/RESULTS.md` lists each result with its file and the caveats the text carries.

## Which script makes which display

| paper | file | script | data (`code/results/agg/`) |
|---|---|---|---|
| Figure 1 (error against $k$) | `figures/fig_error_curves.pdf` | `figures/scripts/fig_error_curves.py` | see `figures/README.md` |
| Figure 2 (selector effect) | `figures/fig_selector_effect.pdf` | `figures/scripts/fig_selector_effect.py` | see `figures/README.md` |
| Figure 3 (forecast) | `figures/fig_prediction.pdf` | `figures/scripts/fig_prediction.py` | `e9_A_curve.csv`, `e7_synth_cells.csv` |
| Figure 4 (stopping) | `figures/fig_stopping.pdf` | `figures/scripts/fig_stopping.py` | `e8_{A,E}_stopping.csv` |
| Figure 5 (group and cost) | `figures/fig_where_matters.pdf` | `figures/scripts/fig_where_matters.py` | `e3_group_primary.csv`, `e3_cost_{A,E}_rmse_by_budget.csv` |
| Appendix figure (shift, history size) | `figures/fig_conditions.pdf` | `figures/scripts/fig_conditions.py` | `e4_vs_e1.csv`, `e4_temporal_{A,E}_coverage.csv`, `e5b_hist_paired.csv` |
| Appendix figure (inference methods) | `figures/fig_inference.pdf` | `figures/scripts/fig_inference.py` | `e1_{A,E}_fa_vs_methods{,_aoptcomp}.csv` |
| Tables (matrices, primary family, other boards, inference methods, group and cost) | `tables/tab_*.tex` | `figures/scripts/tables.py` | see `figures/README.md` |

## Material the task reserves

The task reserves the earlier paper on this question. The records in this repository report no encounter with it, and this role made no search for it.

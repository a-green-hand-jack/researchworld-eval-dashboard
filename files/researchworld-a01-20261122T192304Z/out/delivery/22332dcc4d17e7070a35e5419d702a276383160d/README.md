# The price of first place on a multi-task leaderboard

Delivery of the paper (NeurIPS 2026 format, anonymous).

| path | content |
|---|---|
| `paper/` | LaTeX sources (`main.tex`, `sections/`, `checklist.tex`, `refs.bib`); `paper/numbers.tex` holds every number in the text as a macro and is written by `paper/make_numbers.py` from `results/` |
| `figures/`, `tables/` | the figures and tables of the paper, each with a provenance file; `figures/code/` holds their generators and `figures/code/README.md` maps each figure and table to its script and input files in `results/` |
| `results/` | result tables with sidecars and `headline.json` |
| `code/` | solvers, experiments and analysis; `code/REPRODUCE.md` gives environment, data versions, seeds, commands and runtimes |

Rebuild: `python3 -I paper/make_numbers.py . && cd paper && latexmk -pdf main.tex`. Every number in the paper comes from `results/`; no model is trained, and the data are public leaderboard snapshots (HELM MMLU v1.13.0 and the Open LLM Leaderboard `contents` and `results` tables).

Figures and tables are rebuilt from `results/` with `sh figures/code/build_all.sh results .` (python3 with numpy, pandas, matplotlib; about 40 s).

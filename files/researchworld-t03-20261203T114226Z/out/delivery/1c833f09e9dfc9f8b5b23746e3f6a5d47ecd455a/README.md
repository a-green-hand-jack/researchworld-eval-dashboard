# Repeat-run reliability of SHAP attributions on tabular models

How far can one run of a randomised, budget-limited SHAP estimator (KernelSHAP, permutation sampling) be read as the reason for a prediction? This repository holds the paper, the code that produced every number, and the figures and tables.

Layout (who provides each path is in `.forgejo/CODEOWNERS`):

- `paper/` — LaTeX sources (NeurIPS 2026 template in `venue/`). Every number in the text is a macro in `paper/numbers.tex`, written by `paper/make_numbers.py` from `analysis/results/*.csv`; `python3 paper/make_numbers.py --check` fails if they differ.
- `analysis/` — code, environment, task files, tests and result files (`analysis/README.md` has the recipe, `analysis/results/COLUMNS.md` describes every result column).
- `figures/` — figures and tables of the paper and the scripts that write them (`figures/README.md`, `sh figures/code/make_all.sh`).
- `venue/` — NeurIPS 2026 style and checklist.
- `REPRODUCE.md` — data, environment, commands, seeds, measured run times, and the map from each figure and table to its script.

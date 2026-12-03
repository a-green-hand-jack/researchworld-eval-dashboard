# paper-repo

The delivered paper: *Is One SHAP Run Enough? A Budget-Indexed, Decision-Level Reliability Audit of Single-Run Shapley Attributions on Tabular Models* (NeurIPS 2026 format, anonymous).

- `paper/` — LaTeX sources (`main.tex`, `sec/`, `refs.bib`, filled `checklist.tex`); the system builds `document.pdf` from `paper/main.tex` (`.forgejo/document.json`).
- `figures/`, `tables/` — the delivered figures and tables the paper includes; `figures/make/` holds the scripts that draw them from `results/summary/`, and `figures/make/README.md` maps each figure and table of the paper to its script and input files (`figures/make/build_all.sh` rebuilds all).
- `results/`, `code/` — the released results (compact per-instance and per-cell statistics) and the code that produces them; `code/README.md` gives the environment, data acquisition, run commands and a map from each script to the table or figure it feeds.
- `venue/` — the venue's template and requirements.

Code and data are released as the anonymous supplementary ZIP of the submission (at most 100 MB); the raw per-run arrays of the main grid are not included and are rebuilt by `code/analysis/build_summary.py`.

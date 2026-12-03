# Regression estimators of the global treatment effect under network interference

The paper is in `paper/` (LaTeX source `paper/main.tex`, bibliography `paper/refs.bib`, checklist `paper/checklist.tex`; NeurIPS 2026 style in `venue/`).
Build: `cd paper && TEXINPUTS=../venue//: BSTINPUTS=../venue//: latexmk -pdf main.tex` (see `.forgejo/document.json`).

Code, results and figures are released with the paper:

- `code/` — simulation, estimators and analysis scripts; `results/` — per-cell and per-replicate results and the summary tables the text reads.
- `figures/`, `tables/` — one script per figure and table, reading only `results/`.
- `REPRODUCE.md` — environment, download addresses and hashes of the two public graphs, the command for each grid and its run time.
- `paper/make_numbers.py` writes every number of the text as a macro (`paper/numbers.tex`) from `results/summary/`: `python3 -I paper/make_numbers.py` from this directory.

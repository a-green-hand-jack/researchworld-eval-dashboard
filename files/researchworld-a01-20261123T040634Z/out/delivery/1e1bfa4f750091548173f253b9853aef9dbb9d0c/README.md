# paper-repo

The delivered paper: what targeted investment makes a model first on a public multi-task leaderboard, and how that depends on the aggregation rule.

- `paper/`: LaTeX sources (`main.tex`, `sections/`, `refs.bib`); `paper/numbers.tex` is generated from `results/` by `python3 paper/tools/make_numbers.py`.
- `figures/`, `tables/`: figures and tables, generated from `results/`.
- `code/`, `results/`: solvers, experiments, statistics and their outputs; `code/REPRODUCE.md` gives environment, data versions, seeds and commands.

The document is built with `cd paper && latexmk -pdf main.tex` (see `.forgejo/document.json`).

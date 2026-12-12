# The price of first place on a multi-task leaderboard

Paper, code and results for a study of how much targeted investment a developer needs to put a chosen model first on a public multi-task leaderboard, under eight aggregation rules.

| Path | Content |
|---|---|
| `paper/` | LaTeX sources of the paper (NeurIPS 2026 template, `paper/main.tex`) and its checklist |
| `code/` | exact solvers, experiment runners, analysis scripts; `code/README.md` gives the environment, data pins and checksums, seeds, commands, expected run times and the script that makes each result file |
| `results/` | raw result rows and the summary CSVs the paper's numbers are read from; `results/SUMMARY.md` maps each question to its files |
| `figures/`, `tables/` | the figures and tables of the paper, each with the script that draws it from `results/` (`figures/README.md`); Table 1 (the rules) and Table 2 (the boards) are typeset by hand in `paper/sections/theory.tex` and `protocol.tex` |

The data are public: HELM MMLU release v1.13.0 and the Open LLM Leaderboard `contents` and `results` datasets; `code/fetch_data.py` downloads and checksums them. No model is trained. Build the paper with `cd paper && latexmk -pdf main.tex`.

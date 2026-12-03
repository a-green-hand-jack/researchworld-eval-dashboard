# Regression estimators of the global treatment effect under network interference

Paper source and everything that produces its numbers, figures and tables.

| path | content |
|---|---|
| `paper/` | LaTeX source (`main.tex`, `sec/`, `checklist.tex`, `refs.bib`); built with the NeurIPS 2026 style in `venue/` |
| `code/` | the simulation bench (`netgate/`), grid and analysis scripts, `PREREG.md` (the diagnostic and interval, fixed before grid e7) |
| `results/` | per-replicate and per-cell results of every grid, `SUMMARY.md`, `provenance.json` |
| `figures/`, `tables/` | the delivered figures and tables with the scripts that draw them (`figures/FIGURES.md`) |
| `REPRODUCE.md` | environment, seeds, data checksums, the command for every grid and the script for every figure and table |

All simulations are CPU-only Python. The two public graphs (Stanford3, ego-Facebook) are downloaded from their sources as described in `REPRODUCE.md`; outcomes are synthetic.

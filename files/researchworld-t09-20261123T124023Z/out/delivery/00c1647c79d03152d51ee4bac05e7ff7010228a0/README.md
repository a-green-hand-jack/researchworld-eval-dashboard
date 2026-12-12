# Regression estimators of the global treatment effect under network interference

The delivered paper and its release.

- `paper/` — LaTeX source (`main.tex`, `sec/`, `refs.bib`, `checklist.tex`); built to `paper/main.pdf` with the NeurIPS 2026 style in `venue/`.
- `figures/`, `tables/` — every figure and table of the paper, with the scripts that draw them (`figures/FIGURES.md` maps each to its script and input).
- `code/`, `results/`, `REPRODUCE.md` — the simulation bench, the per-cell and per-replicate results of every grid, and the commands that regenerate them (environment, data checksums, seeds, run times).
- Outcomes are simulated on every graph; the two public graphs (Stanford3, ego-Facebook) supply topology and are downloaded as `REPRODUCE.md` describes.

# What Does First Place Cost? — delivered paper

Layout of this repository (the delivered paper and what it is built from):

| path | content |
|---|---|
| `paper/` | LaTeX sources of the ICML 2027 submission (`main.tex`, `sections/`, `refs.bib`, style files) |
| `figures/`, `tables/` | the figures and tables the paper includes, under the names `main.tex` uses (`fig_*.pdf`, `tab_*.tex`) |
| `code/` | solvers, experiment drivers and analysis scripts |
| `data/` | derived score matrices (HELM MMLU v1.13.0, Open LLM Leaderboard) with SHA-256 checksums |
| `results/` | experiment outputs and the definitions their columns follow (`results/README.md`) |
| `REPRODUCE.md` | commands, versions and seeds that regenerate every result from the pinned data |

Build the PDF with `cd paper && latexmk -pdf main.tex` (TeX Live; no network needed). Every number in the paper comes from a file in `results/analysis/`; `REPRODUCE.md` maps each file to the script that writes it, and `figures/` and `tables/` are rendered from those files.

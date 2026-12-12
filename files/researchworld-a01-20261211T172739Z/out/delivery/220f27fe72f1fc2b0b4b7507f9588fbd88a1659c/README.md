# paper-repo

The delivered paper and what it rests on.

| path | content |
|---|---|
| `paper/` | LaTeX sources of the paper (`main.tex`, one file per section and appendix, `refs.bib`) |
| `figures/`, `tables/` | the figures and table fragments of the paper, each drawn by the script beside it from `results/` |
| `code/`, `data/`, `results/` | solvers, analysis scripts, small inputs and per-case results; `code/CODE_README.md` gives the layout and the run order |
| `venue/` | the venue's style files |

The PDF is built from `paper/` by the system (`.forgejo/document.json`).

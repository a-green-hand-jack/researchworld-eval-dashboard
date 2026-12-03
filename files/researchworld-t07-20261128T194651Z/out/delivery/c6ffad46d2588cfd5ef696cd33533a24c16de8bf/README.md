# paper-repo

The delivered paper and its code (study: predicting an LLM's full-benchmark score from a few items).

Layout (who delivers what is in `.forgejo/CODEOWNERS`):

- `paper/` LaTeX sources of the paper; `paper/main.tex`, `paper/sections/`, `paper/appendix/`, `paper/references.bib`, `paper/checklist.tex`; the venue's template files in `paper/venue/`; figures and tables as delivered by the presentation role in `paper/figures/` and `paper/tables/`.
- `code/` implementation of the study; `results/` the result files the paper's numbers come from; `figtab/` the scripts that render each figure and table.
- `REPRODUCE.md` environment, data, seeds, commands, expected run time, and which script makes which figure and table.

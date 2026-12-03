# paper-repo: the delivered paper and its code

Layout (owners in `.forgejo/CODEOWNERS`):

- `paper/` — LaTeX sources of the paper (`main.tex`, `sections/`, `references.bib`); `paper/venue/` holds the venue's template files and checklist.
- `figures/`, `tables/` — the delivered figures and tables, with the scripts that draw them.
- `code/` — all code, with `code/README.md`: environment and versions, data acquisition, seeds, commands, expected run time, and which script makes each figure and table.
- `results/` — the cached result files the figures and tables are computed from.

The built PDF is on the `document` branch; it is not committed.

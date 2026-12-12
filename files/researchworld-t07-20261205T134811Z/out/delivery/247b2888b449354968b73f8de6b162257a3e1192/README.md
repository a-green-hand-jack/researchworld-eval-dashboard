# Predicting a new LLM's full-benchmark score from few items

Delivery root of the study. Layout (who delivers what is in `.forgejo/CODEOWNERS`):

- `paper/` — LaTeX sources of the paper (`main.tex`, sections, appendix, `refs.bib`, checklist); builds to `paper/main.pdf`.
- `venue/` — the venue's template files and format notes the paper builds against.
- `figures/`, `tables/` — the delivered figures and tables, with the scripts that make them (what each script produces is listed in `figures/README.md`).
- `code/`, `results/` — the analysis code and the per-case result files the paper's numbers are read from.
- `REPRODUCE.md` — environment and versions, data acquisition (pinned commit), seeds, commands, expected run time, and which script makes each table and figure.

Build the paper: `cd paper && python3 make_numbers.py && latexmk -pdf main.tex` (`make_numbers.py` writes `numbers.tex` from `results/`; every in-text number is a macro of it).
Anonymised code archive for the venue (about 25 MB, without the 94 MB `per_case.parquet`, the raw synthetic replications and the raw cubes): `python3 paper/make_archive.py code_archive.zip` from the repository root.

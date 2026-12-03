# paper-repo

The delivered paper and the code released with it. Layout (owners in `.forgejo/CODEOWNERS`):

| Path | Content | Owner |
| --- | --- | --- |
| `paper/` | LaTeX sources of the paper (`main.tex`, sections, `references.bib`, appendix, checklist) | paper-repo |
| `venue/` | the venue's official template files and checklist form | venue-repo |
| `figures/` | figures included by the paper, with the scripts that make them | figtab-repo |
| `tables/` | tables included by the paper, with the scripts that make them | figtab-repo |
| `code/` | analysis code, environment, data-fetch steps, seeds, commands, run times, `code/README.md` (reproduction notes) | experiment-repo |
| `results/` | result files the figures and tables are built from, and complete per-case results | experiment-repo |

The built PDF is not committed; the system builds it from `paper/main.tex` (`.forgejo/document.json`).

`paper/numbers.tex` is generated from `results/` by `python3 -I paper/scripts/make_numbers.py results paper/numbers.tex` (run from the repository root); every number in the text is one of its macros. `paper/claim_rows.md` lists, for each result sentence of the abstract and the introduction, the result file and row behind it.

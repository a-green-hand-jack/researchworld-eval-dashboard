# paper-repo

Delivery root of the study. Layout (see `.forgejo/CODEOWNERS`):

- `paper/` — LaTeX sources of the paper (built by the system from `.forgejo/document.json`).
- `code/` — all code and the reproduction notes (environment, data version, seeds, commands, run time, script-to-figure/table map).
- `results/` — result files the paper's numbers come from.
- `figures/` — scripts and rendered figures/tables included by the paper.

## Provenance of the citation of the data's companion study

Title, authors, venue and arXiv number of Zhang, Dorner and Hardt (`paper/refs.bib`, key `zhang2025misses`) come from entry 6 of the supplied
`starter_literature.md` (`/initial-state/inputs/0/`); the data repository, its commit and its MIT license come from the supplied `data.md`.
The paper states no content of that study beyond what the code's contact record (`code/README.md`) covers: the repository's README, `data_utils.py`
and four method files of the `benchpred` package. The count of methods compared in that study, also given in the starter entry, is not used in the paper.

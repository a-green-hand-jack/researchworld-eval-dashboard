# Regression-based GATE estimation under network interference

Layout of the delivery (who writes each path: `.forgejo/CODEOWNERS`):

- `paper/`: LaTeX sources of the paper (`main.tex`, `sections/`, `references.bib`, `checklist.tex`); the system builds `paper/main.pdf`. `paper/numbers.tex` holds every in-text number as a macro and is written by `paper/make_numbers.py` from `code/results/summary` (`cd paper && python3 make_numbers.py ../code/results/summary ../tables > numbers.tex`).
- `venue/`: the venue's official template files and checklist material.
- `figures/`: delivered figures (PDF, one JSON sidecar each with the data it draws, its input file and commit and its generator), named by their number in the paper.
- `tables/`: delivered tables (LaTeX fragments and the CSV of cells behind each).
- `figtab/`: generators of the figures and tables (`figtab/*.py`) and the caption text of each (`figtab/captions/`).
- `code/`: all code (library, grid scripts, analysis, tests), the per-claim summary files behind every number, and `code/README.md` with environment, data, seeds, commands, run times, and the script that produces each table and figure. The per-replication results of every grid (729 MB, too large for the supplementary archive) are the release `per-case-results` of `experiment-repo`, one tar per grid; `code/README.md` says how to unpack them next to `code/analysis`.

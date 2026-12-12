# paper-repo

The delivered paper and its code. Layout (owners in `.forgejo/CODEOWNERS`):

- `paper/` — LaTeX sources of the paper (`main.tex`, sections, appendix, bibliography; ICLR has no checklist, the AI use statement is in `main.tex`).
- `template/` — the venue's official LaTeX template files (ICLR 2027 kit).
- `figures/` — delivered figures and tables, and the scripts that render them.
- `code/` — analysis code, data-access steps, seeds, run commands and reproduction notes.

Where the code, data steps and the script-to-figure/table map are is stated in `code/README.md` once delivered.

## Contact with the reserved paper

The task reserves one published paper. Each role's record, as the role reported it:

- `paper-repo` (report): none that this role knows of; it did not search for or guess the reserved paper.
- `idea-repo` (idea): none recognised; it did not search for or guess the reserved paper, and used the starter literature and method-name searches (listed in its `prior_work.md`).
- `venue-repo` (venue): no chance contact that it knows of. It read nine PPI-related papers accepted at ICML, NeurIPS and ICLR in 2024–2025 only for page, float and reference counts and for the structure of abstracts and introductions (`accepted_papers/sample.csv` in its repository); none studies shortening PPI intervals with labels, unlabeled data and predictor fixed.
- `story-repo` (story): none known; it ran no literature search and no web fetch, and used only the frozen material, the Brief and its neighbors' repositories and wikis.
- `figtab-repo` (presentation): none; it did not search for, open or read any part of the reserved paper, and built the figures and tables from the supplied data and the result files of experiment-repo.
- `experiment-repo` (analysis): none; it did not search for, open or read the reserved paper or any page about it, and used only `ppi-python` 0.2.3 with its example data, the starter literature relayed by `idea-repo`, and the other roles' briefs and outlines (its record is in `code/README.md`).


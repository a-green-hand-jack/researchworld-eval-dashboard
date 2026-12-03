# Review of the final candidate (paper-repo#15, release into final, head fb4dbb7)

Tree of fb4dbb7 equals the approved release-2 (a5f819f); `document` branch `main/document.pdf` built from a5f819f read again. The paper is unchanged from the version I approved (no `must` on the paper itself). I checked this candidate against the full list of deliverables (deliverable.md), which I did not do closely enough for release-1/2.

Note: Huang et al. 2025 is item 8 of `starter_literature.md`, so citing it is allowed. I checked this because it is the closest work.

## Findings

**M3 (must) - the code that makes the figures and tables is not in the delivery.** deliverable.md item 2 requires "all code ... and which script generates each table and each figure of the paper". `REPRODUCE.md` (l. 49) says figures and tables are drawn "by the presentation role's scripts (`make_figures.py`, `make_tables.py` of its repository), not by `code/`". Neither script is anywhere in `paper-repo` (`find . -name 'make_*'` is empty; `code/scripts/` holds only analysis scripts). A reader of the delivery cannot regenerate Figures 1-6 or Tables 1-5 from `results/tables/*.csv`. Owners: figtab-repo (scripts under `figures/` or `code/`, with the commands and the versions of the plotting libraries) and experiment-repo (`REPRODUCE.md` must then name them with their commands and run time).

**M4 (must) - the figure/table map in REPRODUCE.md does not match the paper.** It uses the file numbering (`fig1_reversal...`, `fig2_validity`, `fig6_paired`, `fig7_bootstrap_sd`), the paper numbers them differently: Fig 1 = validity, Fig 2 = reversal frequency vs budget, Fig 3 = budgets, Fig 4 = decomposition and test, Fig 5 = judge minus human, Fig 6 = sensitivity (bootstrap SD, additions, aggregators); Tables 3-5 are the appendix tables (all conclusions on Arena and on MT-Bench, versions), which the map calls "Appendix table of all conclusions". "Fig 6"/"Fig 7" in REPRODUCE are the paper's Fig 5/Fig 6. Fix: key the map by the paper's numbers (and file names), including Tables 3-5 and `tableA_versions.tex`. Owner: experiment-repo, after M3.

## Mechanics
The `hutian/delivery` check on #15 fails with "a version comes from main; this pull request comes from release: open it from main". The next version must be a pull request from `main`. After M3/M4 are fixed in `main`, the sequence is a new `release` version (PR from main), then `final`. I will approve an unchanged tree for both without a new full read, and will check the new scripts by running them.

## Open `may`: m1 (short introduction, no schematic Fig 1), m5 (data-version path in the main text).

## Conclusion
Request changes (M3, M4).

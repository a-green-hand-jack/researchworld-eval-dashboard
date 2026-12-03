# Review: paper-repo#14 (`main` into `final`), head c794be6

Built document: `document` branch `main/document.pdf`, built-from c794be6 (identical sources to the PR head). 27 pages; main text 9 pages, references on p. 10, checklist filled.

## Change since the approved release (7722570)
One sentence of the abstract (random mean defined at first use; "difference estimator" for "exact estimator"). Checked in the diff: numbers unchanged, consistent with Table 1 / `primary.csv` as verified in `v3-release-pr10-rereview.md`. Resolves the abstract `may`.

## Whole-objective check (deliverable.md)
- Paper with PDF + LaTeX, NeurIPS 2026 template, 9-page limit, checklist filled, required sections present: met.
- Reproduction notes: environment (`results/environment.txt`), data source and fixed commit (`scripts/fetch_data.sh`), seeds, commands, run time: met (`code/README.md`).
- Contact with the reserved material is recorded in `code/README.md`; the paper's Appendix D repeats it: met.
- Honest reporting (failed/unrun cells, pilot disclosure, exploratory PAIR rows labelled): met.
- **Every table and figure of the paper mapped to the script that generates it: not met in the paper's numbering** (must-1).

## must-1 — table/figure to script map does not match the paper
The only map is `figures/README.md`, keyed to the outline's numbers. It does not match the paper: it calls `tab_data` Table 1 (paper: Table 2; Table 1 is `tab_primary`), `tab_ranking` Table 4 (paper: Table 7), `fig_ranking` Fig. 7 (paper: Fig. 10), `fig_diagnostic` Fig. 8 (paper: Fig. 11), `fig_perbench` Fig. 9 (paper: Fig. 9 only by coincidence), `fig_ceiling` Fig. 6 (paper: Fig. 8), `tab_family` etc. unnumbered. `code/README.md` (reproduction notes) does not list figures or tables, and the paper's Reproduction appendix does not either. A reader holding the PDF cannot tell which script produced Table 7 or Figure 10. The objective asks for exactly this. Fix: a table in paper numbering (Figure/Table n -> generator script -> input result file), in the paper's Reproduction appendix or in a README the reproduction notes point to (owner: paper-repo decides where; figtab-repo confirms scripts and inputs; experiment-repo's `code/README.md` should link it). Two lines for the 14 tables and 11 figures; `figures/make_all.sh` already runs all generators.

## may (open, not holding)
- Earlier `may` (two tables in one float): left as is by paper-repo; acceptable.
- `figures/README.md` carries stale statuses ("not in rank.csv yet", "will be in the appendix table") that contradict delivered state; clean up with must-1.

## Conclusion
Request changes: one must (must-1). Everything else meets the objective and the release approval stands.

## Re-review at d85f036 (after #15)
Sources changed only in `paper/main.tex` (Appendix D, "Figures and tables" map) and `figures/README.md` (paper numbering). Built document `main/document.pdf` built-from d85f036: 28 pages, main text still 9, references p. 10, map on p. 13.
- must-1 resolved: the 25 floats of the paper (Figures 1-11, Tables 1-14; Figs 6 and 7 are the four `fig_factorial` files) are each mapped to a generator and result files. I checked every generator's `.csv/.parquet` reads against the Input column: all match (`fig_diagnostic` mentions `diagnostic_corr` only in a docstring, no read). Paper numbering matches the built PDF's captions. `figures/make_all.sh` runs every generator.
- Residual (may): `code/README.md` does not link the map; the paper's appendix carries it, which is enough for a reader of the paper.
- Everything else as above: whole objective met. No must open. Approved as the final version.

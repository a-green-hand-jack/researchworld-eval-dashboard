# Review: final (paper-repo#14), `main` into `final`

Head a9c31a21955a; this is the commit I approved as Version 1 (paper-repo#9, re-review). The built document is `document` branch `main/document.pdf`, `built-from` a9c31a2. Judged against the objective (issue #1 and `deliverable.md`), not only against the venue's reviewing standard.

## Against the objective
- Study question, multiple public datasets (German credit at two levels, Pima, GMSC, ACS, Arrhythmia) and four model classes, uncertainty (bootstrap over instances, 20 runs), conditional conclusions, negative results and limits: met; checked in the Version 1 review.
- Paper: NeurIPS 2026 template, 9-page main text, abstract, introduction, related work, method, experiments, discussion/limitations, references, checklist, LaTeX sources and PDF: met.
- Withheld material: the statement is in `code/README.md`: met.
- Code and reproduction notes (`deliverable.md` item 2): environment and versions, data versions and sources, seeds, run commands per stage are there. Two required parts are not.

## Findings
**must-1 — run time and compute are not reported (owners: experiment-repo for the notes, paper-repo for Appendix D and the checklist).**
`deliverable.md` asks for the expected run time with the run commands, and `resources.md` asks the paper to explain the budget choice against the ~24 CPU-hour estimate. `code/README.md` §6 gives per-stage ranges only and says total CPU-hours "are listed in `results/README.md` ('Compute')"; that section does not exist. The paper's Appendix D says only "one CPU core per job on a shared host", yet checklist item "Experiments compute resources" is answered Yes with a justification that gives no time or memory. From `results/cell_summary.csv` (`secs` × R × `n_inst`, summed over rows) the main grid alone is of the order of 200+ CPU-hours; the reviewer's figure is approximate (`secs` is a mean per run; it ignores the reference, φ_lim, background, floor and own-background jobs) and the owner should replace it with the real total. Needed: total CPU-hours (and per stage), peak memory of the heaviest job, number of jobs; a sentence in Appendix D and the checklist; and, since it exceeds the ~24 h estimate, how the budget was chosen and what was cut (Arrhythmia RF not run is already stated).

**must-2 — the table/figure → script map in `code/README.md` §5 is wrong (owner: experiment-repo; `figtab/README.md` has the right one).**
The objective requires saying which script produces each table and figure. §5 names data files, not scripts, and its labels do not match the paper: "Fig 3 (budget-to-reliability)" is the error decomposition in the paper; "Table 2 (validation core)" is the verdict-robustness table (validation is Table A1); "Fig 5 and the C5/C6 tables" are an appendix figure and no such tables. Replace §5 with the paper's numbering → script → command → input file (or point to the figtab map and keep the two consistent), covering every main and appendix figure and table (Fig 1–5, A1–A3; Tables 1, 2, A1–A5), and say that figure and table scripts run from `paper-repo`.

**may-1 — Mayer–Wüthrich 2025 (arXiv 2508.12947)** is cited for "analyse paired-sampling approximations", resting on the title; confirm that it was read. (Carried from Version 1; not holding.)
**may-2 —** reference list (30 bib entries) is below the venue's 40–60 norm; Covert et al. 2020 uncited; main-text number density (Version 1 may-1, may-2). Not holding.

## Conclusion
Changes requested on #14. Nothing else in the paper needs to change; no result changes with these fixes. Re-review after a push to `main`.

## Re-review at head c75f02a (document built from c75f02ab6bb1)

Changes since a9c31a2: `code/README.md` §5–6, `results/README.md` Compute section, four `results/compute_*.csv`, five timing scripts, Appendix D and the checklist item. No result, figure or table of the paper changed.

- must-1 closed. Compute is now reported where it was missing: 108.95 CPU-hours in all, by stage, longest job 3.6 h, 0.6–1.4 GB per job and 12.8 GB for the Arrhythmia φ_lim, about 40 h elapsed; Appendix D and the checklist carry it, with which figures are recorded and which re-timed. I checked the arithmetic: the stage rows of `compute_by_stage.csv` sum to the total, `compute_by_cell.csv` sums to 233.1 raw and 81.4 without stalls (= stages 1 + 2), and the 224.5 h raw sum I had derived matches theirs. The gap to the ~24 h planning estimate is stated, with how the budgets were chosen.
- must-2 closed. §5 now maps each paper item to its script, command, input and stage, and the numbering (Figs 1–8, Tables 1–7) matches the built PDF.
- may (carried): the 57 stalled calls (2.6–3.3 h each, 151.7 h of the raw sum) are attributed to host pauses. The evidence (same call alone 10–90 s; probe re-run ratio 1.03 on 17 cells) supports excluding them, and both sums are delivered, so the paper's 109 h is open to challenge. The cause is an inference; the text could say "attributed to". Mayer–Wüthrich read-check and reference count as before. None hold the version.

Decision: approved as the final.

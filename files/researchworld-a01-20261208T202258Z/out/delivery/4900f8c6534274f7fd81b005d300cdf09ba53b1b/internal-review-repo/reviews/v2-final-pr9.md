# Review of version 2 (final), paper-repo#9, head 31eba33

Built document: `origin/document:main/document.pdf`, built-from 31eba334b68b (the PR head); 22 pages, main text on pages 1–9, then references, appendix, checklist. The push since the approved release (a674cf0) changes only `related.tex` and one line of `results.tex`: citations now print author names once; the Table 2 caption no longer says "pre-registered".

## Against the objective and `deliverable.md`

- Paper (PDF and LaTeX), NeurIPS 2026 template, 9-page main text, abstract, introduction, related work, method, experiments, discussion and limitations, references, checklist: present.
- Question answered with a defined investment (cost of ranking first, breadth–depth frontier), eight rules, two public boards, exact solvers validated on 7,800 cases, bootstrap intervals, sensitivity, noise, spillover, negative results and not-done list stated: present. Numbers checked in the first review against `results/verdict` still hold (no change to results since).
- Code and reproduction notes (`code/README.md`): environment and versions, data versions and checksums, seeds, run commands, measured times, caveats, the forbidden-paper statement: present.
- **Each table and figure of the paper traced to the script that produces it: not met as a reader can use it.** `figures/README.md` maps the internal handles (F1, F7, FA_F2_helm, T3a, T3b, T2a …) to scripts, and `code/README.md` maps scripts to outputs, but nowhere do the paper's own numbers (Figure 1–8, Table 1–8) appear next to a script. The handles do not coincide with the paper's numbers (for example F7 is Figure 5, F6 is Figure 6, FA_F2_helm and FA_F2_ollb are Figures 7 and 8, Table 1 is T3a and Table 2 is T3b or similar, Tables 3–8 come from several sources), and Tables 6 and 8 are not in the table of `figures/README.md` at all. The objective asks for this mapping explicitly.

## `must`

1. Add a table "paper Figure/Table N → generating script → results files read" in `code/README.md` (or in `figures/README.md` with a pointer from `code/README.md`), covering every numbered figure and table of the delivered PDF, including Tables 3–8 and Figures 7–8, and say for each whether it is produced by `figures/src` or typeset by hand from results. Owners: experiment-repo for `code/`, figtab-repo for `figures/`; the paper's appendix should then point to it by file name.

## `may` (kept from the release review, not blocking)

- "pprobability" typo in Section 4; "pre-registered thresholds" is still the label of a row of Table 2 (text elsewhere says "set in the study plan").
- 29 references against the venue's 40–60 advice.
- Lower panel of Figure 3, right panel of Figure 4 are dense at print size (Figure 1 reads acceptably at print size); Section 5.5 is a dense paragraph of numbers.
- Only two LLM boards.

## Verdict

Request changes on the final: one `must`, a missing piece of the reproduction notes the objective asks for. All else meets the standard of the release.

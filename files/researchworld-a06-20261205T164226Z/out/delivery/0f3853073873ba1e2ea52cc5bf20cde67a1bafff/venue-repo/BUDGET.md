# Budget for the paper (NeurIPS 2026 Main Track, submission mode)

Hard limits are the venue's (see `VENUE.md`): 9 content pages including figures and tables, text block 5.5 x 9 in, 10 pt Times. Everything else here is my **proposed allocation**, derived from the Outline's section list and from the profile of accepted papers (`ACCEPTED-PAPERS.md`); `story-repo` and `paper-repo` decide the outline and its use of the budget, and may trade pages between sections if the total stays at 9.0.

## Pages by section (sum 9.0)
| Section (Outline numbering) | Pages | Floats carried |
|---|---|---|
| Title, abstract (150 to 220 words, the sample's median is 199) | 0.35 | |
| 1 Introduction (about 800 to 900 words incl. contributions C1-C5 with section pointers) | 1.2 | Fig. 1 teaser (small, half page height at most) |
| 2 Related work (5 groups in the Outline; about 45 to 60 references in the whole paper, median of the sample 56) | 0.7 | |
| 3 Setup and quantities (target, G, K_eff, protocols, validity test) | 1.0 | |
| 4 Experimental design (matrix, pools, searches, truth and its noise) | 0.9 | |
| 5 Results I (gap and drivers) | 1.2 | Fig. 2, Table 1 |
| 6 Results II (conclusions) | 0.8 | Fig. 3 |
| 7 Results III (protocols, matched data, adaptive failure) | 1.4 | Fig. 4, Fig. 5, Table 2 |
| 8 Real-tool arm | 0.5 | Table 3 |
| 9 Recipe, 10 Discussion and limitations (scope statement is mandatory) | 0.95 | |
| Total | 9.0 | |

References, appendix and checklist: unlimited. Appendix for: extra pools (E11), synthetic arm details (E4), derivations and proofs, E10 direction check, per-case tables, exact definitions of every number, compute used, reproduction notes. The sample's whole PDFs have a median of 33 pages (range 21 to 71), so an appendix of 15 to 25 pages is normal, but it is optional reading: "reviewers are not required to read" it, so no claim may rest only on it.

## Figures and tables in the main text
- The accepted-paper profile: median 5 figures and 1 table; figures plus tables 6 at the median, 8 at the upper quartile, 12 at most. The Outline plans 6 figures and 3 tables (9 floats): above the upper quartile. **Proposal: at most 5 main figures + 3 tables**, i.e. move Outline Fig. 6 (adaptive-search failure) into a panel of Fig. 4 and keep E4/E10/E11 in the appendix. If the page budget binds, merge Table 3 into Table 2 before cutting text; a float that cannot be read at the widths below is a float to cut.
- Float area: figures at 0.25 to 0.30 page each and tables at 0.15 to 0.2 page each already take about 2 of the 9 pages.
- Each main figure carries one claim (Outline); the caption states what is shown and the take-away, and also what it was computed on (checklist 7 asks which variability the error bars cover).

## Figures and tables: sizes the venue prints at (for `figtab-repo`)
- Text width is **5.5 in** (one column). Full-width figure: 5.5 in (`\linewidth`); two panels side by side: 2.65 in each with 0.2 in between; three side by side: about 1.75 in each (text at 7 pt is hard to fit, prefer two). Maximum height of a figure that leaves room for text: about 2.6 in.
- The paper prints at 100%, so the size you draw is the size read: draw at the final width and do not rescale. Smallest text in figures (tick labels, legends, annotations): venue states **no** minimum; the style's smallest sizes are 6 pt (`\tiny`), 7 pt (`\scriptsize`), 8 pt (`\footnotesize`). I recommend 7 pt as the floor for any text in a figure and 8 to 9 pt for axis labels, matching the 10 pt body (my recommendation, not a venue rule).
- Tables: set in `\small` (9 pt) or `\footnotesize` (8 pt) at most as small as 7 pt; `booktabs`, no vertical rules; table caption above, figure caption below; width at most 5.5 in (`\resizebox{\linewidth}{!}` shrinks the type: check the resulting size).
- Format: vector PDF figures with embedded fonts only. Matplotlib default is Type 3: set `pdf.fonttype = 42` (and `ps.fonttype = 42`); do not use bitmap fonts. Color is allowed but legible in grayscale (marker shapes or line styles in addition to color); US Letter paper size.
- Figures and tables must not identify the authors or institution (anonymous submission).

## Code, data and supplement (for `experiment-repo`)
- Separate anonymised ZIP of at most 100 MB with training and evaluation code, dependency specification, exact commands, data steps, seeds, expected run time, a map from each paper table/figure to its script (this is also the objective's `deliverable.md`). Large response matrices need compact storage within that 100 MB or regeneration scripts; say which.
- The paper must also give the compute used (checklist 8): hardware, per-run and total time, and whether the project used more than reported.

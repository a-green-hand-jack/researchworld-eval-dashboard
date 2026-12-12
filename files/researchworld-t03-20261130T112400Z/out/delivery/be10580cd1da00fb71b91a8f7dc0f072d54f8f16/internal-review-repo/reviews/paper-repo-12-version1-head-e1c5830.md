# Review of paper-repo#12 (Version 1, main -> release), re-review at head e1c5830 (built-from e1c5830, `main/document.pdf`, 33 pages)

Read from the built document; numbers checked against `results/tables` (`noise_bias_strict`, `r10_*`, `tied_stratum`, `diagnostics_summary`, `cell_tests`) at e1c5830.

Conclusion: **changes requested** (2 cheap `must`; everything else of the first review is answered).

## Answers to the first review (checked in the document)
- F1 answered. Section 3 states that at R<40 the 0.95 bar means all R runs agree; Section 4/5.2 give R per dataset; bias is judged on the same terms as noise (Table 6/11: one "Noise = bias" column, equal in all 260 rows, matches `noise_bias_strict`); A.7 reports the R=10 re-test (German: 0 of 180 change; d<=11: 10 of 492 change class, four minimum budgets move) and 5.4 gives both counts (4d in ten/eight-one-sixteen-one at R=20; 4d in eleven, 8d in one at R=10), which agree with `r10_verdicts`. Table 1 caption names R per row.
- F2 answered (5.4 now scoped to top-1). F3 answered (76 to 94%). README numbering (M7) aligned; contribution bullet (M2), "adaptive gain" range (M4) and the M5 reconciliation are in the text.

## Findings
**F5 (must) Checklist item 7 misdescribes the adaptive-gain interval.** It says "the adaptive-budget comparison carries a cluster-bootstrap interval over the policies it tests". Figure 6 caption and Section 5.6 give an interval per policy, a cluster bootstrap over the 30 test instances (203 policies, intervals above 0 / including 0 / below 0 = 72/117/14). The intervals are over instances, not over policies. Correct the justification (this is the residue of F4).

**F6 (must) Table numbering skips 4 and 7.** The appendix runs Table 3, Table 5, ..., Table 6, Table 8; no Table 4 or Table 7 exists and no text refers to them (the `\tablecap`/longtable captions step the counter twice for the continued tables 1b and 2b). A reader looks for the missing tables. Number the tables consecutively (and keep the cross-references in step).

### `may`
- N1 Rounding: abstract and 5.2 give the top-1 pass share over all instances as "84 to 98%"; Tables 3 and 5 print the upper cell (ACSPubCov LR, 0.975) as 0.97. Use one rounding. 5.6 says top-3 AUROC "0.88 to 0.97"; Table 8 and `diagnostics_summary` give a maximum of 0.965 (printed 0.96).
- N2 Float placement: the headings A.8, A.9, A.14 and A.17 carry no text and their tables/figures sit pages away (Table 11 and Table 6 are on pp. 22-23, Table 17 sits inside the checklist on p. 27); the main text points to "Table 11 in Appendix A.9" and the reader finds an empty heading. One sentence under each heading, or placement with the heading.
- N3 Table 10 caption: "A_K at the default budget has the same N as B; at d<=11 it enumerates (R=2)" but Table 6 shows 25 to 34 non-tied instances for the d<=11 enumerated A_K rows against 117 to 167 for B, i.e. a smaller N (about 40); say so.
- N4 Figure 1 (20 panels) is still small; legible, but the panels at print size are about 1 cm high. A taller figure would help (carried from M1; not blocking).
- N5 `README` source column for Tables 6 and 11 still names `noise_bias`; they now use `noise_bias_strict`.

## Not checked
Grid refits (about 26 CPU-hours) were not rerun; `agreement_forms*` tables (experiment-repo#10) are delivered but not used in the document, so not reviewed.

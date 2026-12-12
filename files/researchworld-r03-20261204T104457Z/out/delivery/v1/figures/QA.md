# Display placement checks

Use the PDF the system built on `paper-repo`'s `document` branch, not an independent build. Pair `dev/document.pdf` (or the candidate equivalent) with its `built-from`; a stale PDF is not evidence for a newer source revision. The standalone generator checks every output graphic at 396 PDF points (5.5 in) using `check_pdf.py`.

## 2026-12-04: assembled review of `ddae11f5a3b933546b90b7535271326f30b01266`

- US Letter (612 × 792 PDF points). Figures 1 and 2 on pages 5 and 7 and appendix figures on pages 16–18 had native 396-point vector form widths. PyMuPDF extracted every DejaVu Sans figure span at 9.0003 PDF points; `pdffonts` confirmed embedded CID TrueType for the plots and Type 1 fonts for body/tables.
- Inspected F1, T1, F3 at placement: symbols, CI endpoints, column headings, budget/support axes and caption relationships are legible without scaling. T1 headings and data are set at `\small` (8.9664 PDF points, i.e. 9 TeX pt), within the 108–504 PDF point text bounds.
- The system log identified one 8.32 TeX pt overflow in `h1-sensitivity.tex`. PDF measurements confirmed the right edge of the Families heading at 512.3 vs a target limit of 504 PDF points. The subsequent source update shortens the documented-sibling subset label; verify the corresponding system rebuild before treating it as checked.
- This inspection predates the two paired probe-value rows added to T1. Check the same table positions on the candidate including those rows.

## 2026-12-04: corrected assembled review of `912c72097012e7c401992408d5c221a0f015a1ae`

- Inspected the system PDF visually and measured the seven placed figures and fourteen tables. Figure forms are 396 PDF points and plotted text is 9.0003 PDF points; table text is 8.9664 PDF points. Main F1/T1/F3 occur on pages 5/6/7 at full width where appropriate. Fonts remain embedded outline fonts.
- The `h1-sensitivity.tex` table now spans x=114.7–495.1 on page 14 (target 108–504), with no type shrink. The other thirteen booktabs blocks fit; the widest right edge anywhere in a table is 495.1. No overfull boxes in this build log. The two new paired T1 rows are present and fit (table x=126.6–483.2, page 6).
- Checked captions against the scorer mapping: F1 signs and matched fixed targets, T1 covariance/decoder comparison and paired interval convention, F3 retained episodes and same-cell no-query comparator; the appendix keeps simulated, MTEB, exact-version and OLL evidence separate. No broken or clipped displays observed. This does not certify later candidates or any additional figure/table not yet placed.

For a follow-up, `pdfinfo` checks dimensions, `pdffonts` checks embedding, and PyMuPDF `page.get_text('dict')` exposes each span's `font`, `size`, `bbox` and `text`, with `DejaVuSans` identifying figure labels. Check that table headings, cells and rules stay in the text block and visually inspect page renders for crowding and clipped marks. The system build log locates any `Overfull \hbox` at its source fragment; do not work around it by shrinking the table.

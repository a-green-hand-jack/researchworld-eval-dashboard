# Placed-display check in the system build

Checked `paper-repo`'s `document` branch at `dev/document.pdf` with `dev/built-from` equal to `41f83f6734e0e68e001383b494344bace50d9171`. This is an assembly check, not a final-version approval. No local manuscript build was used.

| Placed display(s) | PDF page | Checked |
|---|---:|---|
| Fixed-rule primary anchor and matched-error sensitivity | 6 | Labels and whisker symbols clear at 6.75 in; two comparison rows; 9 TeX pt extracted. |
| Fixed-rule depth and budget sweep | 7 | All six panels and axis labels intact at 6.75 in; 9 TeX pt. The sweep now precedes References. |
| Binary fitted target mismatch | 7 | Labels intact at 3.25 in and 9 TeX pt; `1`, `231`, `24` agree with the verified seed pairs; plot lies in the left column before the statements. |
| Directional budget extension and anchor discordances | 11 | Plot and table intact; 9 TeX pt. Discordance table preserves all four rows (primary/sensitivity and directional/box). |
| Fixed-rule diagnostics, count-law equality and audit behavior, refinement | 12 | All four tables intact; 9 TeX pt. Own vs latent inclusion, wrong under/above, and failures remain separate. |
| Fixed-rule LP fallbacks | 13 | Endpoint-status headings intact and legible, 9 TeX pt. |
| Binary quantile jump, proxy by depth, and masking rates | 14 | Full-width tables intact at 9 TeX pt. Headings distinguish calibration from histogram repeat depths. |
| Binary fitted TV calls | 15 | Table intact at 9 TeX pt; rendered on a float-only appendix page in this intermediate build. |

Checks: visible-page inspection, plain-text figure/table/caption labels, `displays/audit_pdf.py` on the figure/body rectangles with `--min-pt 9` and known literal text, and `pdffonts` (all fonts embedded Type 1; no Type 3 or TrueType). The captions are outside the figure/body rectangles. Source files and verified regeneration commands are mapped in `paper-repo/displays/README.md`.

The K=4 display assets exist at this commit and their standalone vector export was checked, but this specific system build does not yet place them. Recheck the full candidate after insertion and reflow: all main figures before References, including the depth sweep; the K=4 figure's legend, 9 pt native placement and panel depth labels; the fitted appendix table headings and count-bracket columns; no clipping or stranded result floats. Appendix page numbers above are not stable across builds.

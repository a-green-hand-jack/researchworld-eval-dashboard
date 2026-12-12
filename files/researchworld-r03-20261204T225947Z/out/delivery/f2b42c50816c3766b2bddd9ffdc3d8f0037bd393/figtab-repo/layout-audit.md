# Placed-asset audit

## Candidate #9

Reviewed the system-built PDF whose `built-from` and pull request head both equal `d0d498ef56e31c9f72e82c18e6918e453cf90a57`; PDF SHA-256 `56fdc69b13236bc527fed7758b0a4a50d1dc57d4e5bade2c78e3a92c5e87d6c3`. The same form/box audit measured all three figure labels at ≥9.034 TeX pt on physical pages 6, 7, and 16. All 12 tables are 9.000 TeX pt (pages 6 and 13–16); the widest table remains 393.54 bp within the 396 bp column. The new post-lock overlap table on page 14 and Figure 2's separated 0/2/5/8 error ticks were checked at placement. Figures 1–2 and Table 1 are in the eight-page main text; the gain diagnostic and supporting tables are in the appendix. No clipped cells or labels, overlapping error ticks, or Type 3 fonts. `presentation/input-sha256.txt` validated against all ten delivery CSVs. Running `python3 -m presentation.build --output /tmp/figtab-candidate-repro` regenerated identical outputs and input manifest; all 12 display tests passed.

## Intermediate dev layout

Audited **system-built** `paper-repo:document/dev/document.pdf`, `built-from` `33f7a5878b443b0876ea436542a5538bcd9f0885`, PDF SHA-256 `d7b83c936a303e7e2de5664eae04fe5a846db4b7cc6f3b8ccb8e5ab02857b493`. This is an intermediate 24-page dev build (references start on physical page 9), not a release candidate. The newer panel-overlap placement is not in this build.

| Asset | Physical PDF pages | Smallest extractable label/body type |
| --- | --- | --- |
| F1, F3, F2 (Figures 1, 2, 3) | 5, 7, 14 | 9.034 TeX pt each |
| T1 | 6 | 9.000 TeX pt |
| Appendix Tables 2–11 | 13–16 | 9.000 TeX pt each |

Measurement: PyMuPDF text spans cropped to each visible figure or tabular (excluding caption and narrative), converting PDF points to TeX points by `72.27/72`. Crop bounds came from the placed figure forms and horizontal table rules. Figure placement is 396.012 PDF bp (396 bp native × TeX PDF-form scale 1.00003); the widest table rules span 393.54 bp, inside the 396 bp text block. Caption text is the NeurIPS template's 10 pt style; extracted sizes vary slightly with microtype expansion. `pdffonts` reports embedded Type 1 or CID TrueType and no Type 3. The visual check used rendered pages 5–7 and 13–16; no clipped table cells or figure labels. The operational upper plot had crowded 5/6 tick labels, even though it passed the type tolerance. The generator and asset on dev `7bd72d00768fff937f35e0f42ecb790c02c84f83` remove the 6 tick while preserving both tolerance labels; its standalone regenerated PDF passes the 8 pt target. No result or scale transformation changed.

Editorial placement note for report owner: in this build, top floats place F1 before the end of the evaluation protocol and T1 between parts of the main probe-value paragraph. F3 precedes the gain-diagnostic subsection on p. 7. It may read better to place the floats after their introductory paragraphs if pagination permits; do not shrink them to force a fit. Recheck the overlap table, corrected F3, and final page placements against the version's exact `built-from` before signing off.

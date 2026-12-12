# Presentation QA

The delivered pipeline and artifact-to-script map are in `paper-repo` under `figures/`. Use the system's `document` branch to check placement; do not build a competing manuscript PDF.

## First full placement audit

System `dev/document.pdf` built from `9098a459453fb1d23ae21a68631ac76a489f9e1a`, PDF SHA-256 `669a6acde924fce7242da34d65b6d9533037e9963592fd66cb0bf7f4ae9debbf`.

- Figures 1–4 on physical pages 4, 6, 7 and 12: embedded TrueType, 9.28 TeX pt minimum at placement. The three main figures were also visually reviewed in grayscale. Styles, markers and legends remain distinguishable; no clipping or text overlap in the display regions.
- Paired table on page 5 and appendix reachability, accounting and first-pass sensitivity tables on pages 13–14: 9.00 TeX pt minimum in the table regions. The wrapped first HELM witness in Table 5 was measured as 8.91 TeX pt under local PDF glyph scaling; increased table font size to 9.25 TeX pt in the generator to avoid this undersizing.
- The single-scale OLL plot at a 10-point cap obscured visibly distinct small reachability rates. Added a labeled zoom inset while maintaining the shared outer y-axis and existing cap/budget settings. Standalone type-size checks pass after the inset addition.
- This first measurement did not include the revised matched-field rows. See the candidate audit below for the corrected export and final captions.

## Candidate v1 placement audit

System `dev/document.pdf` built from `0f97b53fff075ef78a9fb54e137e45d43e800b0b`, the exact `candidate-v1` source revision of paper pull request #4. PDF SHA-256 `9ac2ef0b291fc43f1c3da534819fe7642f156bbef1a0e83ef6a51a7c3700b19c`.

| Displays | Physical PDF pages | Smallest placed size |
|---|---|---:|
| Figures 1–3 | 4, 6, 7 | 9.28 TeX pt |
| Figure 4 | 11 | 9.28 TeX pt |
| Table 1 | 5 | 9.25 TeX pt |
| Tables 2–5 | 12–13 | 9.25 TeX pt |
| Table 6, including wrapped witness text | 14 | 9.22 TeX pt |

All text fits the column and is legible in grayscale. All figure fonts are embedded TrueType and no Type 3 font appears in this candidate PDF. The inset caption now identifies the close-up of the small OLL 10-point rates. At the 40-point cap and breadth two in Figure 3, the full OLL board has 356 mean and 498 median newly successful challengers, while omitting IFEval gives 568 mean and 187 median, from the same 4,572 primary challengers. Those source counts match the left–right reversal of the circle and triangle markers; the deletion puts an additional median challenger already first, excluded as captioned. Table 4 now identifies the matched retained targets under each rival-field screen, and Table 5 reports count ranges over actual deletions, not sampling error. Regenerating the complete figure/table bundle from the candidate's result data reproduced every artifact byte-for-byte. No presentation blocker remains.

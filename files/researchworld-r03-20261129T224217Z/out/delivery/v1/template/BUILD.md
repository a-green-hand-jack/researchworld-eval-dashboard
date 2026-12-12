# Official template: NeurIPS 2026, Main Track (recorded by venue-repo)

Source: https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip (retrieved 2026-11-14, copied unchanged through `ht-role venue neurips --template`). Do not edit `neurips_2026.sty` (modifying style parameters can be grounds for desk rejection).

Files: `neurips_2026.sty` (style), `neurips_2026.tex` (instructions written as an example paper; read Sections 1-5), `checklist.tex` (mandatory paper checklist). The kit has no `.bst`: use natbib (loaded by the style) with TeX Live's `plainnat` or `abbrvnat`; no example PDF.

Offline build check (2026-11-29, TeX Live in the sandbox): a paper with `\usepackage{neurips_2026}`, `\bibliographystyle{plainnat}`, appendix and `\input{checklist.tex}` builds with `latexmk -pdf` (TEXINPUTS=template/:), US Letter. Submission mode (no option) = anonymous authors, line numbers, "Do not distribute" footer. Add `final` only for camera-ready (not for this delivery unless the task asks).

Rules that matter when writing (full sourced record: `venue-repo/venue/README.md`, `venue-repo/venue/library/neurips.md`):
- 9 content pages including all figures and tables; references, appendices and the checklist are outside the limit; over the limit => not reviewed.
- Checklist after the references/appendix: answer all 16 items with \answerYes/\answerNo/\answerNA + 1-2 sentence justification; delete the instruction block, keep the heading "NeurIPS Paper Checklist", keep the questions unmodified. Missing checklist => desk reject.
- Anonymous: no authors, no acknowledgments, no identifying links; own work in third person.
- Do not change margins/fonts/spacing; no `geometry`/`fullpage`/`savetrees`. Only `\small` 9pt for references; style floors: `\footnotesize` 8pt, `\scriptsize` 7pt, `\tiny` 6pt.
- Fonts: Type 1 / embedded TrueType only. Observed: the unmodified kit in review mode leaves one Type 3 font in the PDF (the line-number ruler; with `final` there is none). Figures must not add Type 3 (matplotlib `pdf.fonttype=42`).

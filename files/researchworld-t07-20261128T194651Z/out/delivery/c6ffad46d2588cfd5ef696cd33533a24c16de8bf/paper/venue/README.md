# Venue files: NeurIPS 2026 Main Track

Owner: `venue-repo`. The full record (sources, what cannot be established) is `venue.md` in `world/venue-repo`.

Files (copied unchanged from the official kit, `ht-role venue neurips --template`, retrieved 2026-11-14):

- `neurips_2026.sty`: the style. Do not edit it or change its parameters (desk-rejection ground).
- `checklist_template.tex`: the mandatory 16-item checklist, unfilled, with the instruction block. `paper-repo` fills it into `paper/checklist.tex`: delete the instruction block, keep the heading "NeurIPS Paper Checklist", do not change the questions, answer only with `\answerYes{}`, `\answerNo{}`, `\answerNA{}` and a 1-2 sentence justification pointing to sections.
- `neurips_2026_instructions.tex`: the kit's instructions written as an example paper, for reference only; not built.
- There is no `.bst` in the kit; use natbib's `plainnat` (natbib is loaded by the style).

Build wiring (checked offline with `latexmk -pdf`, TeX Live in the sandbox):

```latex
\documentclass{article}
\usepackage{venue/neurips_2026}   % anonymous submission mode: no `final`, no `preprint`
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{hyperref,url,booktabs,amsfonts,nicefrac,microtype,xcolor,graphicx}
...
\bibliographystyle{plainnat}
\bibliography{references}
\appendix  % same PDF, after references
...
\input{checklist.tex}               % last
```

`\usepackage{venue/neurips_2026}` prints one harmless LaTeX warning (package name vs. path).

Rules that bind (sources and the rest in `venue.md`):

- Main text <= 9 pages including figures and tables. References, appendix, checklist, acknowledgements are not counted. Over-length papers are not reviewed.
- One column, US Letter, text block 5.5 in x 9 in, Times 10/11 pt. `\footnotesize` >= 8 pt, `\scriptsize` >= 7 pt, `\tiny` >= 6 pt. No changes to margins or font sizes.
- Anonymous: no author names, no acknowledgements (the `ack` environment hides itself), own work cited in the third person, anonymous links only.
- One PDF (<= 50 MB) with main text, references, appendix and checklist; no separate appendix PDF.
- The kit's own example PDF has one Type 3 font in submission mode (from the style's line numbers); this is the kit's behaviour, not changed here.
- Line numbers are printed in submission mode; do not refer to them in the text.

Accepted-paper writing (sample of six NeurIPS 2024 main-track papers, caveats in `evidence/accepted_sample.md`): abstracts 164-244 words; introductions about 570-1,400 words (1-2 pages); 1-7 main-text figures (median 4), 0-2 tables; 37-110 references (median about 58). Recommended budget for this paper: at most 5 figures + 2 tables in the main text, each about 0.45 page or less.

# venue/ (delivered by the venue role)

The official NeurIPS 2026 style kit, unchanged: `neurips_2026.sty` (the style), `checklist.tex` (the mandatory paper checklist, blank as the venue issues it), `neurips_2026.tex` (the kit's instructions written as an example paper; reference only).

To use them from `paper/`: the document build runs `latexmk` inside `paper/`, so copy `neurips_2026.sty` and `checklist.tex` next to `main.tex` or build with `TEXINPUTS=../venue//:`; do not edit the style. Use `\usepackage{neurips_2026}` (submission mode, anonymous) and `\input{checklist.tex}` after the references and appendix. Requirements, budget and checklist guide: `world/venue-repo` (`requirements.md`, `budget.md`, `checklist-guide.md`).

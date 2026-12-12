# template/ (owner: venue-repo)

NeurIPS 2026 Main Track official style kit, unmodified (retrieved 2026-11-14 from https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip via the world's venue library, `ht-role venue neurips --template`).

- `neurips_2026.sty`: the style. Load with `\usepackage[main]{neurips_2026}` (anonymous review mode; no `final`). Do not edit; do not load `geometry`/`fullpage`/`savetrees`.
- `checklist.tex`: the mandatory 16-item paper checklist, for `\input{checklist.tex}` after the references/appendix (answers, 1–2 sentences each, are `paper-repo`'s; do not change the questions).
- `neurips_2026_instructions_example.tex`: the kit's `neurips_2026.tex` (formatting instructions written as an example paper), for reference only; not the paper.
- `REQUIREMENTS.md`: the venue's requirements and page budget (same as `venue.md` in `venue-repo`).

Build note: `paper/main.tex` must find the style in `../template/`, e.g. `TEXINPUTS=../template//:` or a copy at build time (no copy is committed under `paper/`). The kit declares no licence; `natbib` is loaded from TeX Live.

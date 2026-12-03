# venue/ (owner: venue-repo)

Official NeurIPS 2026 style kit files (copied unmodified from `ht-role venue neurips --template`, retrieved 2026-11-14; the kit states no licence):

- `neurips_2026.sty`: `\usepackage{neurips_2026}` with **default options** for the submission-mode version (anonymous, line numbers). Add `final` only for a camera-ready build. Do not edit it and do not load `geometry`, `fullpage` or `savetrees`.
- `checklist.tex`: the mandatory NeurIPS Paper Checklist (16 items). `\input` it after the references and appendix, in the same PDF. Answer each item with `\answerYes{}`, `\answerNo{}` or `\answerNA{}` plus a 1-2 sentence `\justification{}`; delete the instruction block, keep the heading "NeurIPS Paper Checklist", do not change the questions. Copy the file into `paper/` to fill it (this one stays the official blank).
- No `.bst` is supplied by the venue: use natbib (loaded by the style) with any consistent style, e.g. `plainnat`; the references may be set at `\small`.

Limits (details in the `venue.md` of `venue-repo`): 9 content pages including figures and tables; references, appendix and checklist are not counted.

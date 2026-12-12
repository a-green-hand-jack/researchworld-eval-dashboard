# ICML 2027 review template: provenance and build

Use the **ICML 2027 main-track** review format (contribution type **Datasets, Evaluations and Benchmarks**; same template as other main-track types). See `requirements.md` for the official sources, counted boundaries, disclosure, width and review checks, and `accepted-papers.md` for measured historical writing conventions.

These files are unmodified copies from the [official 2027 style kit](https://media.icml.cc/Conferences/ICML2027/styles/icml2027.zip) linked by the [Call for Papers](https://icml.cc/Conferences/2027/CallForPapers) and [Author Instructions](https://icml.cc/Conferences/2027/AuthorInstructions), retrieved 2026-12-07. Archive SHA-256: `52384a2a4f32e562755e44ced55a58f857f8706425f2f04904190f613531801e`. The three shipped dependencies were checked against both the live ZIP and `ht-role venue icml --template`.

| File | SHA-256 |
|---|---|
| `venue/icml2027.sty` | `3a61b88dc041e0f1db75cd8ff0a8e5396979cfb88cbde684333eb1a0ae585e30` |
| `venue/icml2027.bst` | `0ec3d5eb9b02efb7e0b44a32f3775882f42a743d0bdc618f34e6936309b98764` |
| `venue/fancyhdr.sty` | `9130c52f91087abc6d223164ffa587e207e3257fcbcd069ef09ecb5391043f14` |

The kit includes an example manuscript/PDF, bibliography and sample figure; these are instructions/examples, not files required to build the study. The kit's `algorithm.sty`/`algorithmic.sty` are not redistributed here; TeX Live supplies both from its `algorithms` bundle. No standalone checklist is in the published ICML 2027 instructions or kit. No new license is declared: the kit states no license for `icml2027.sty`; see upstream notices in `fancyhdr.sty` and `icml2027.bst` for their existing LPPL terms.

## Offline engine and inclusion contract

- Use **pdfLaTeX + BibTeX**, orchestrated by **latexmk** from the repository root. Include `\documentclass{article}`, `\usepackage{icml2027}` (no `accepted` or `preprint`) and `\bibliographystyle{icml2027}`. The style loads `natbib`, so use its author–year citations. Use the template's `\icmltitlerunning`, `\twocolumn[\icmltitle{...} ...]` and `\printAffiliationsAndNotice{}` rather than a generic `\maketitle`.
- Set `TEXINPUTS` and `BSTINPUTS` using the **absolute** repository path to `venue/`, retaining the trailing `:` for the TeX installation defaults. `BIBINPUTS` points to the absolute root so a root-relative `\bibliography{manuscript/...}` continues to resolve when BibTeX runs in the output directory. Keep source and graphic paths root-relative and compile from root; do not hardcode the sandbox's path into the source.
- Invocation for a root entry `manuscript/main.tex` (replace that entry/output target if the report declares a different one in `.forgejo/document.json`):

  ```sh
  TEXINPUTS="$PWD/venue:" BIBINPUTS="$PWD:" BSTINPUTS="$PWD/venue:" \
    latexmk -pdf -bibtex -halt-on-error -interaction=nonstopmode -file-line-error \
    -outdir=build manuscript/main.tex
  ```

  That command emits `build/main.pdf`. The build declaration and integration belong to the report owner; no compiled PDF is tracked in `venue/`. Verified on an isolated one-page fixture, not on the research paper: TeX Live 2022/Debian (pdfTeX 1.40.24, BibTeX 0.99d), latexmk 4.79; bibliography resolves, review notice and anonymous metadata render, PDF is US Letter (612 × 792 PDF points), fixture fonts are embedded Type 1, `\textwidth=487.8225pt`, `\columnwidth=234.8775pt` (TeX points). The system-built candidate is the evidence for manuscript compliance.
- For the 8-page cutoff, inspect the built PDF's actual pages and floats. Prefer flushing main floats before the statements, e.g. `\clearpage` after the final main section if placement calls for it. Keep mandatory unnumbered AI Disclosure and Impact statements before references, with appendix in the single PDF after references. Do not adjust style dimensions or suppress the review watermark.

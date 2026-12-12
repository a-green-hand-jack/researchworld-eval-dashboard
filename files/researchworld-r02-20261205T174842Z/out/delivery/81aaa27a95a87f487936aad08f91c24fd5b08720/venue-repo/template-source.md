# Official ICML 2027 style: source and build integration

[Style Files](https://media.icml.cc/Conferences/ICML2027/styles/icml2027.zip), linked from the [ICML 2027 Author Instructions](https://icml.cc/Conferences/2027/AuthorInstructions) and [Call for Papers](https://icml.cc/Conferences/2027/CallForPapers), downloaded 2026-12-05. The archive SHA-256 is `52384a2a4f32e562755e44ced55a58f857f8706425f2f04904190f613531801e`. All files under `template/` in the venue repository match their respective archive members byte-for-byte. The archive has no checklist. The project vendors only the necessary three files (listed below) to the paper tree. `example_paper.tex` is the official instruction/example retained separately in the venue repository, not the manuscript or boilerplate to claim as project prose. `algorithm.sty` and `algorithmic.sty` are not vendored; if used, use the installed TeX Live `algorithms` package. The example `.bib`, PDF, and example illustration are not build dependencies of the paper. No license for the kit as a whole was found in the archive or cited venue pages; preserve upstream notices, and do not infer a license from this record.

| Paper tree path | SHA-256 |
|---|---|
| `venue/icml2027.sty` | `3a61b88dc041e0f1db75cd8ff0a8e5396979cfb88cbde684333eb1a0ae585e30` |
| `venue/icml2027.bst` | `0ec3d5eb9b02efb7e0b44a32f3775882f42a743d0bdc618f34e6936309b98764` |
| `venue/fancyhdr.sty` | `9130c52f91087abc6d223164ffa587e207e3257fcbcd069ef09ecb5391043f14` |

**Root-relative build contract.** Article class; use `\usepackage{icml2027}` without `accepted` or `preprint`, and `\bibliographystyle{icml2027}` with the real bibliography. The official example loads `hyperref` before `icml2027`; if needed, omit `hyperref` and use `\usepackage[nohyperref]{icml2027}` without otherwise changing the format. Keep asset and bibliography references root-relative in `paper/main.tex`. The agreed build entry from the paper checkout is `bash paper/build.sh`, with input `paper/main.tex` and output `paper.pdf`. The inspected script sets `TEXINPUTS` and `BSTINPUTS` with `venue/` first, `BIBINPUTS` with the repository root first, and keeps the trailing `:` for default search paths. Its LaTeX command is:

```sh
latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
  -outdir=.build/paper -jobname=paper paper/main.tex
```

The script checks the built PDF is under 10,000,000 bytes before copying it to the root output. This is the integration recipe, not a claim that a built manuscript passed format checks. Do not commit a generated manuscript PDF; the system build and declaration in the paper tree are authoritative.

**Review PDF ordering:** title/abstract and numbered main body, through main results and discussion/limitations, including all main floats (within pages 1–8); then unnumbered `AI Disclosure Statement` and `Impact Statement`, then references, then in-PDF appendices. Flush pending main-body floats before exempt sections. If placing a page boundary, format the short impact/disclosure sections immediately after (they do not count); do not allow pending main-body content into page 9. Acknowledgments, author-identifying links and metadata, and a NeurIPS-style checklist do not belong here. See `requirements.md` for conditions and `conventions.md` for a nonbinding display budget.

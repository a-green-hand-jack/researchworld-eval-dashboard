# Which benchmark probes transfer to a new model family?

This study asks which whole benchmarks to run on a new model when only a small panel can be evaluated, and how accurately the remaining individual scores can be predicted. It studies transfer across model lineages on MTEB embedding scores and examines generative models separately on Open LLM Leaderboard v2.

The delivery tree separates the paper and its reproduction materials:

| Path | Contents |
| --- | --- |
| `manuscript/paper.tex` | LaTeX entry point; the release includes the built `paper.pdf` |
| [`sources/`](sources/) | Bibliography and consulted-source notes |
| [`analysis/README.md`](analysis/README.md) | Start here to retrieve the pinned public inputs, reproduce the CPU analysis, or use the panel selector and decoder |
| [`analysis/SCHEMA.md`](analysis/SCHEMA.md) | Per-case evidence, score definitions, and data redistribution boundaries |
| [`figures/README.md`](figures/README.md) | Display generation and figure/table provenance |
| [`venue/README.md`](venue/README.md) | Official template and format requirements |

If cloning the sources, run `git lfs pull` to fetch the case archive and bulk result tables. The [analysis instructions](analysis/README.md) explain how to regenerate them.

To build the PDF from the delivery root with TeX Live (including `latexmk` and BibTeX):

```sh
TEXINPUTS=./venue/: latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error -jobname=paper manuscript/paper.tex
```

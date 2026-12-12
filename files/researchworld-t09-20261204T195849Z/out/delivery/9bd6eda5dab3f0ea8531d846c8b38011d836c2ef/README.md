# Endpoint Extrapolation in Network Experiments

The manuscript source is [`paper/main.tex`](paper/main.tex). The PDF in the release, `paper.pdf`, uses the unmodified NeurIPS 2026 Main Track anonymous layout. Its review footer is part of that layout, not a record of submission or acceptance.

## Compile the manuscript

From the root, with TeX Live, `latexmk`, pdfLaTeX, and BibTeX:

```sh
mkdir -p build
TEXINPUTS="$PWD/venue:" BIBINPUTS="$PWD:" BSTINPUTS="$PWD/venue:" \
  latexmk -pdf -halt-on-error -interaction=nonstopmode -outdir=build \
  -jobname=paper paper/main.tex
```

The compilation writes `build/paper.pdf`. The LaTeX style and the original instructions are in [`venue/`](venue/); verified bibliographic sources are in [`literature/`](literature/).

## Reproduce the study

Start with [`analysis/README.md`](analysis/README.md) for the pinned CPU environment, checksum-verified SNAP download, simulation commands, and summary definitions. In a Git checkout, run `git lfs pull` before using the delivered primary records or summaries; alternatively, regenerate both from the pinned inputs and seeds. The SNAP edge list is downloaded from its public source rather than redistributed; all outcomes and treatment assignments are synthetic. [`analysis/PRIMARY_MANIFEST.md`](analysis/PRIMARY_MANIFEST.md) identifies the independent primary streams, the graph and method cells, and the overlapping run that must not be counted twice. [`figures/manifest.md`](figures/manifest.md) maps the figures and tables to their inputs and generation commands. With the analysis and rendering dependencies installed, `sh figures/regenerate.sh /tmp/gate-figures` renders every display into a separate directory.

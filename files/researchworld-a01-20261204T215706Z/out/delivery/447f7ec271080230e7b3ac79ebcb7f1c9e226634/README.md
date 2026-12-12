# How Many Tasks Must Improve to Win a Multitask Leaderboard?

The LaTeX entry point is [`paper.tex`](paper.tex), in the unmodified ICML 2027 review format. The official LaTeX and BibTeX styles are in [`venue/`](venue/); the paper does not require fetching a style or other input from the network at build time.

To compile from the source bundle, use TeX Live with `pdflatex`, `bibtex`, and `latexmk`, from the bundle root:

```sh
TEXINPUTS="$PWD/venue//:" BSTINPUTS="$PWD/venue//:" BIBINPUTS="$PWD:" \
  latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error -outdir=build paper.tex
```

This writes `build/paper.pdf`. The release includes a system-built copy at `paper.pdf`.

## Reproduce the results

Start with [`analysis/README.md`](analysis/README.md) for the CPU environment, pinned downloads, seeds, commands, and run times. [`analysis/SCHEMA.md`](analysis/SCHEMA.md) maps the derived outputs to their computing functions and explains how to read per-entrant records, exact cap intervals, and verification status. [`presentation/README.md`](presentation/README.md) gives the rendering commands, dependencies, and script-to-display map.

To regenerate all outputs, install the analysis and rendering dependencies described above, then run from the bundle root:

```sh
bash analysis/reproduce.sh
python3 presentation/rendering/render.py --results analysis/reproduced --out presentation
```

Then compile the paper with the LaTeX command above. The renderer's default input, `analysis/results`, is the shipped set of derived results; use `analysis/reproduced` as shown to render from your own run.

The core reproduction includes seeded verification. To additionally check all 123,552 Open LLM rule budgets and statuses by independently enumerating all six-task supports, run this after the core reproduction:

```sh
(cd analysis && OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python3 -m audit.validate --cache cache --root reproduced --open-all)
```
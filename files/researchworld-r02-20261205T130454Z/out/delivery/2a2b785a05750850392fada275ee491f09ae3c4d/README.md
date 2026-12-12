# Auditing latent coverage of conformal composition sets

- **Paper:** `build/paper.pdf` in the release, with LaTeX sources in [`manuscript/`](manuscript/) and the official ICML 2027 style in [`template/`](template/).
- **Experiments and generated data:** [`reproduction/README.md`](reproduction/README.md) gives the pinned environment, data-generation recipes and seeds, rerun commands, and output schema. [`reproduction/RUN_RECORD.md`](reproduction/RUN_RECORD.md) reports timing and numerical fallbacks. Full per-case records and statistical summaries are in `reproduction/data/` and `reproduction/tables/`.
- **Figures and tables:** [`displays/README.md`](displays/README.md) maps each rendered display to its inputs and regeneration command.

The experiments need no external dataset, GPU, or paid service. If working from a Git clone, retrieve the Git LFS objects before using the data or tables. With TeX Live and `latexmk`, build the manuscript from the repository root:

```sh
TEXINPUTS="$PWD/template:$PWD/manuscript:" BSTINPUTS="$PWD/template:" \
  BIBINPUTS="$PWD/manuscript:" latexmk -pdf -interaction=nonstopmode \
  -halt-on-error -file-line-error -outdir=build manuscript/paper.tex
```

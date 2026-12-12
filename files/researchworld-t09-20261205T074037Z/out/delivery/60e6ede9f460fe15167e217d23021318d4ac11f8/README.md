# When Can One Network Experiment Predict Global Rollout?

This release includes the paper (`paper.pdf`), its NeurIPS 2026 LaTeX sources ([`manuscript/main.tex`](manuscript/main.tex)), the CPU simulation benchmark, complete synthetic result records, and the display generators. The public Stanford3 network is used as topology only; the archive is downloaded from its source, not bundled.

## Reproduce or inspect the results

1. If using a Git checkout, run `git lfs pull` to materialize the CSV and Parquet files.
2. Follow [`analysis/REPRODUCE.md`](analysis/REPRODUCE.md) for the pinned dependencies, checked graph download, seeds, commands and expected compute. It includes instructions for replaying one draw, re-aggregating the shipped cases and rerunning the benchmark.
3. [`analysis/SCHEMA.md`](analysis/SCHEMA.md) explains row keys, estimands and denominators; [`analysis/RUN-NOTES.md`](analysis/RUN-NOTES.md) records development failures and the corrected factual-prediction rerun. [`exhibits/README.md`](exhibits/README.md) maps every figure and table to its generator and numeric inputs. The benchmark uses CPython 3.11.2; the figure PDFs were rendered with Matplotlib 3.11.2 and their vector text can be checked with PyMuPDF 1.28.2.

## Build the paper from source

From the root with TeX Live (pdfLaTeX, BibTeX and `latexmk`) available, use the shipped exhibit files and the official style in `venue/`:

```sh
TEXINPUTS="$PWD/venue:" BIBINPUTS="$PWD/manuscript:" \
  latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
  -outdir=build -jobname=paper manuscript/main.tex
cp build/paper.pdf paper.pdf
```

This is an offline preprint build, not a conference submission or an accepted paper.

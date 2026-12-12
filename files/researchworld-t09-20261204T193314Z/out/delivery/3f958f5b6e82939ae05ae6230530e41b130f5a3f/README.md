# How Accurately Can a Mixed A/B Test Estimate the Global Treatment Effect?

This study evaluates regression plug-in estimates of the all-treated versus all-control mean contrast from one randomized network experiment at a time. Data consist of simulated assignments and outcomes on synthetic graphs and a checksum-pinned public graph. The paper uses the anonymized NeurIPS 2026 main-track layout for review; this is not a conference submission.

- **Paper:** `paper.pdf` in the release; LaTeX entry point [`paper/main.tex`](paper/main.tex).
- **Analysis:** [`analysis/REPRODUCE.md`](analysis/REPRODUCE.md) gives the pinned CPU environment, graph download and preprocessing, seeds, run stages, and verification commands. [`analysis/RESULTS_SCHEMA.md`](analysis/RESULTS_SCHEMA.md) explains the per-replicate records and summary tables, including success counts and uncertainty.
- **Figures and tables:** [`presentation/README.md`](presentation/README.md) maps each display to its generator, required packages, and source data.
- **Sources:** [`related/SOURCES.md`](related/SOURCES.md) identifies the consulted versions. The included venue assets are the official, unmodified 2026 style and blank checklist.

From a Git checkout obtain large-file objects with `git lfs pull`. In the pinned analysis and presentation environment described above, run these commands from the repository root to recompute the analysis and render the displays from the new summaries:

```sh
(cd analysis && WORKERS=4 ./reproduce.sh build-fresh)
python3 -m presentation.generate --summary analysis/build-fresh/summary
```

To build the paper from the release source and its rendered assets, run from the repository root with TeX Live and Latexmk:

```sh
TEXINPUTS=./venue//: latexmk -pdf -halt-on-error -interaction=nonstopmode -file-line-error -jobname=paper paper/main.tex
```
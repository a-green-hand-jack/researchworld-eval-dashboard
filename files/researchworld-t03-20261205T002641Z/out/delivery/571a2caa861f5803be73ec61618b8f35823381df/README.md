# When Is One Budgeted SHAP Run Enough?

This release contains the paper (`paper.pdf`), its LaTeX source (`paper/main.tex` and `paper/`), and the complete exact-reference audit of signed top-three SHAP displays on German Credit and ACSIncome. The paper uses the official NeurIPS 2026 main-track style in `venue/` and includes its completed checklist. This is a research report, not a submission or acceptance claim.

## Reproduce the evidence

- [Analysis instructions](analysis/README.md) give the pinned Python environment, source archive URLs and conditions, model and cohort reconstruction, seeds, and commands for full CPU runs or summary replay. The original data are fetched from UCI and the U.S. Census from pinned archives, not redistributed here. If working from a Git checkout, fetch the tracked large files with `git lfs pull` first.
- [Compute and environment validation](analysis/RESOURCES.md) documents the installable wheel lock, measured memory probes, storage sizes, and which phases are counted in the CPU total.
- [Measured results and scope](analysis/RESULTS.md) explains the prespecified decisions and diagnostics. [Evidence map](analysis/EVIDENCE.md) identifies the implementation, inputs, denominators and uncertainty behind each result. [Output schema](analysis/OUTPUTS.md) locates every case/replicate, exact reference, fitted policy and evaluation summary. Cohort, model, randomness and replay manifests are under `analysis/results/`; computation and failure records are in `analysis/results/summary/compute.json` and `analysis/results/summary/failures.csv`.
- [Protocol](protocol/README.md) distinguishes the frozen research questions from the development and disjoint calibration locks. The existing-fit replay is the quickest route to the reported study; the independent refit and fresh-pilot options are described separately. Expect a few CPU-hours of predictor work plus retrieval, environment setup and replay overhead. The main measured pipeline used about 4.50 process CPU-hours on one numerical thread per worker; this is not a wall time or a guarantee about another machine.

To rebuild summary tables from the released per-case outputs without fitting models or downloading the original benchmark data, use the `shap_audit.replay` command documented in `analysis/README.md`. To regenerate figures and LaTeX table fragments from those summaries, use the analysis environment and the plotting dependencies listed in [the presentation instructions](figures/README.md), then run at the release root:

```sh
MPLBACKEND=Agg PYTHONPATH=analysis:figures/scripts python3 -m presentation.render
```

The [figure and table evidence ledger](figures/evidence.json) maps each rendered asset to the generator, observed summary inputs and their digests, and the computing functions. It lists exact regeneration commands and cross-checks rather than relying on numbers extracted from the printed paper.

The release PDF is built from the shipped source. To compile independently with TeX Live, BibTeX and `latexmk`, from the release root run:

```sh
TEXINPUTS=./venue//: latexmk -pdf -interaction=nonstopmode -halt-on-error -jobname=paper paper/main.tex
python3 venue/check_paper.py paper.pdf --manuscript-checklist paper/checklist.tex
```

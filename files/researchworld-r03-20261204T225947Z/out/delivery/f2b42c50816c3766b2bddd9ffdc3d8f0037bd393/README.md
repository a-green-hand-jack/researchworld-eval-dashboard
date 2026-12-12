# Predicting unmeasured benchmark scores across model lineages

The report studies when a few whole-task scores can predict other scores on the same new model. It uses an English MTEB embedding cohort and a separate Open LLM Leaderboard v2 generative scope check.

- **Paper:** [`manuscript/paper.pdf`](manuscript/paper.pdf) is generated from [`manuscript/paper.tex`](manuscript/paper.tex) in the release. The report uses the official NeurIPS 2026 style; it is not a submission or an accepted conference article.
- **Reproduce the results:** [`analysis/README.md`](analysis/README.md) gives the pinned sources, CPU commands, environment, random seeds, and complete case-trace schema. [`analysis/RESULTS.md`](analysis/RESULTS.md) maps the findings to code and generated results. [`analysis/RUN_LEDGER.md`](analysis/RUN_LEDGER.md) records clock and storage measurements, deviations, and failed runs.
- **Rebuild the displays:** [`presentation/README.md`](presentation/README.md) maps the figure and table assets to their inputs and commands. The included figures and table fragments can be used to rebuild the PDF without rerunning the experiment.
- **Verify evidence:** The MTEB case archives in `analysis/cases/` are checksum-indexed; hydrate LFS files first if using a Git checkout. Score-bearing generative cases are regenerated from the pinned upstream snapshot rather than redistributed.

To build the PDF from the release sources with TeX Live, BibTeX and `latexmk`:

```sh
cd manuscript
TEXINPUTS=.:../venue//: BSTINPUTS=.:../venue//: \
  latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error paper.tex
```

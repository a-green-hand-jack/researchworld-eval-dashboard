# One Experiment, Two Endpoints

Research paper and reproducibility materials for the study of regression estimates of the global average treatment effect under network interference.

- **Paper:** [`paper/manuscript.pdf`](paper/manuscript.pdf), with [LaTeX sources](paper/) in the NeurIPS 2026 format.
- **Reproduce the experiments:** [`analysis/README.md`](analysis/README.md) gives the pinned environment, public topology checksums, seeds, commands, and runtimes. [`analysis/RESULTS.md`](analysis/RESULTS.md) describes the per-run records and summaries.
- **Regenerate the displays:** [`figtab/README.md`](figtab/README.md) maps paper figures and tables to their inputs and gives the render command. All input graphs are used as topology only; treatments and outcomes are synthetic.

To rebuild the PDF from a checkout with the rendered display files present, run the build command in [`.forgejo/document.json`](.forgejo/document.json) from the repository root with TeX Live and `latexmk`. The delivered PDF is built from the same source.

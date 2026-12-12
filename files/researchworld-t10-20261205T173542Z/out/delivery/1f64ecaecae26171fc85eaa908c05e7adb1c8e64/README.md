# When Does Nonlinear Score Adjustment Shorten Prevalence Intervals?

This study separates the score’s first-order precision limit, the exact cost of learning a nonlinear control, and the repeated-sampling coverage and width of feasible intervals when the two samples and predictor cannot change.

## Read the paper

The published artifact contains `paper.pdf`. Its LaTeX entry point is [`paper/main.tex`](paper/main.tex), including the completed NeurIPS checklist. The official 2026 anonymous Main Track style and its provenance are in [`venue/`](venue/README.md).

## Reproduce the evidence

- [Analysis and replay](analysis/README.md): CPU environment, verified data acquisition, synthetic laws, estimator code, exact commands, complete repeated-sampling results, and single-draw replay. See also [data and predictor provenance](analysis/DATA.md) and the [measured compute ledger](analysis/COMPUTE.md). A Git checkout of the source needs `git lfs pull` to materialize the result files. The source benchmark arrays are not redistributed.
- [Figure and table generation](displays/README.md): regenerates the paper displays from the statistical summaries and maps each displayed case to its generating inputs.
- [Theory identity check](theory/README.md): executes the finite-support enumeration of the exact variance and studentization identities. This is separate from the interval coverage experiments.

To compile the archived LaTeX sources using the committed displays, run from the repository root with TeX Live and `latexmk`:

```sh
TEXINPUTS=./venue: latexmk -pdf -cd- -jobname=paper -interaction=nonstopmode -halt-on-error paper/main.tex
```

The released PDF is the system build of the approved sources, not a separately committed binary.

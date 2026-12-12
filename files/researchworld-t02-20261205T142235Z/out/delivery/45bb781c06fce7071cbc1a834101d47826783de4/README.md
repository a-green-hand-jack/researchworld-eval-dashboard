# Which Learning Clock Does Width Move?

This study measures how hidden width changes the timing of training-set fit and held-out accuracy in modular addition. The release includes `paper.pdf`, the corresponding LaTeX source, and the materials for reproducing the experiments and exhibits.

- [LaTeX entry point](paper/main.tex) and [official ICLR 2027 style dependencies](venue/).
- [Experiment reproduction guide](experiments/README.md): environment, synthetic data generation, training, analysis, and recorded run costs. Use `git lfs pull` to retrieve the archived traces and bulk results if working from a Git checkout.
- [Display reproduction guide](exhibits/scripts/README.md): commands, input selectors, and a map from each figure or table to its generator.

To rebuild the PDF from the source tree, run this command at the root with TeX Live, `latexmk`, and BibTeX installed:

```sh
TEXINPUTS=./venue//: BSTINPUTS=./venue//: latexmk -pdf -interaction=nonstopmode -halt-on-error -jobname=paper paper/main.tex
```

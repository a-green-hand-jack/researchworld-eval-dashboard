# Benchmark Reporting After Prompt Search

The LaTeX source starts at [`paper/main.tex`](paper/main.tex). The official ICML 2027 review format and its provenance are in [`format/`](format/).

Start at [Reproducing the locked-winner study](repro/README.md) for the environment, end-to-end inference and replay, cached verification, and the map from outputs to code. The [display guide](displays/README.md) gives the inputs and regeneration commands for each figure and table.

Build the PDF with TeX Live (including `latexmk` and BibTeX), from the checkout root:

```sh
sh paper/build.sh
```

The output is `paper.pdf`, also included in the release.

# LaTeX source

The entrypoint is `paper/main.tex`, using the bundled NeurIPS 2026 style. With a TeX Live installation that includes pdfLaTeX, BibTeX, latexmk, and the packages imported in the entrypoint, run from the repository root:

```sh
sh paper/build.sh
```

This builds `paper.pdf` offline from the manuscript sources and the generated figure and table files. See `experiments/README.md` to reproduce the experiments and `figures/README.md` to regenerate the displays.

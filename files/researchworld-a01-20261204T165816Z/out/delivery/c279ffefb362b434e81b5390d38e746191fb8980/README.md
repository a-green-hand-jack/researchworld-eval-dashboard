# How Many Tasks to Take First?

This study compares minimum task breadth under capped score improvements for the mean, median and Borda count on two public, frozen leaderboards. It includes exact breadth calculations, a uniform task-allocation control and design sensitivities. The results concern scores under the stated counterfactual, not training costs or evidence of contamination.

- `paper.pdf`: the release PDF in NeurIPS 2026 format, including technical appendices and the official checklist.
- [`paper/main.tex`](paper/main.tex): LaTeX entry point. With the rendered figures in place, run `bash paper/build.sh` from the root (`latexmk`, pdfLaTeX, BibTeX and standard TeX Live packages).
- [`experiment/README.md`](experiment/README.md): pinned score acquisition, dependencies, seeds, CPU commands, run notes and output schemas. The reported inputs are fetched from their original hosts, not mirrored in this release. Complete derived per-entry outcomes are under `experiment/results/`; materialize Git LFS files if using a Git checkout.
- [`figures/README.md`](figures/README.md): display dependencies and the command that regenerates each figure and table from the analysis outputs. The rendered assets accompany their generators.

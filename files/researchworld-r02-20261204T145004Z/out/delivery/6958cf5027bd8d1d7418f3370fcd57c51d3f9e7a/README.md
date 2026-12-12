# Smaller at Whose Coverage?

This study evaluates whether a smaller conformal region for a compositional response remains smaller when the compared methods must cover the same groups at the same rate. The response is an entire observed composition, not a class label or an inferred latent probability vector.

The LaTeX entry point is [`paper/main.tex`](paper/main.tex). The release includes `paper/main.pdf`, built in NeurIPS 2026 Main Track review format. The layout is a formatting target, not a venue submission. To rebuild the PDF offline from the release root with TeX Live, BibTeX and `latexmk`, run `bash paper/build.sh`. The unmodified style and its provenance are in [`venue/`](venue/README.md); the filled checklist is in [`paper/checklist.tex`](paper/checklist.tex).

- [`analysis/README.md`](analysis/README.md) gives the pinned environment, data download and verification, run commands, and per-case reproduction. [`analysis/RUNS.md`](analysis/RUNS.md) records elapsed times, departures and failed runs.
- [`figures/FIGURE_MAP.md`](figures/FIGURE_MAP.md) maps the exhibits to the computations and provides the rendering command and environment.
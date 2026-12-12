# An Endpoint Accuracy Audit for Network A/B Tests

This study asks how accurately one network A/B test can predict the effect of treating everyone versus treating no one. It uses simulated assignments and outcomes on synthetic graphs and the public SNAP ego-Facebook topology. The PDF follows the anonymous NeurIPS 2026 Main Track template; this artifact is not a submission or acceptance by NeurIPS.

- **Paper:** `paper.pdf` is the generated PDF; [`paper/main.tex`](paper/main.tex) is its LaTeX entry point. [`venue/`](venue/) holds the unmodified venue style and blank checklist; `paper/checklist.tex` is the completed checklist included in the PDF.
- **Reproduction:** Start with [`analysis/REPRODUCE.md`](analysis/REPRODUCE.md) for the CPU environment, public input download and checksum, seeds, commands, observed timings, and deviations. [`analysis/SCHEMA.md`](analysis/SCHEMA.md) maps paper results to the case and summary tables and the functions that produce them. Materialize Git LFS files when using a checkout rather than an unpacked release.
- **Figures and tables:** [`exhibits/`](exhibits/) contains the rendered exhibits and instructions for regenerating them from `analysis/evidence/`.

To build the paper from the root with TeX Live, BibTeX, and `latexmk` installed:

```sh
TEXINPUTS=./venue: latexmk -pdf -halt-on-error -interaction=nonstopmode -jobname=paper paper/main.tex
```

The public graph archive is obtained from its original host, not bundled. No observed platform treatment or outcome is part of the analysis. Literature checks used explicitly supplied starter texts and direct lookups of identified methodological sources. The literature record also notes two unverified identifier requests during a fixed-regression methods lookup (`1912.08789` and `2002.08548`): neither title, abstract, nor body was inspected or used. No encounter with the reserved study was recognized.

# Run-to-run reliability of stochastic SHAP attributions on tabular models

Delivery root of the paper (NeurIPS 2026 main-track format).

| Path | Content | Owner |
| --- | --- | --- |
| `paper/` | LaTeX sources (`main.tex`, `sections/`, `references.bib`, `checklist.tex`, NeurIPS 2026 style); the PDF is built by the system from `.forgejo/document.json` | paper-repo |
| `figures/` | every figure (`fig_*.pdf`) and table (`tab_*.tex`) of the paper, with the scripts that make them (`figures/generators/`; `figures/README.md` maps each output to its script and inputs) | figtab-repo |
| `code/` | experiment code, `REPRODUCE.md` (environment, data, seeds, commands, run times) | experiment-repo |
| `results/` | per-instance, per-budget result tables and summaries, `README.md` documents the schema | experiment-repo |

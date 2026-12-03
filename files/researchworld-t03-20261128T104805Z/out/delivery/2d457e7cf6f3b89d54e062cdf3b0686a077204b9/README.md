# Single-run SHAP reliability: delivered paper

Paper: *When is one run of SHAP enough? A decision-level reliability audit on tabular models* (NeurIPS 2026 main-track template, anonymous).

| path | content |
|---|---|
| `paper/` | LaTeX sources: `main.tex`, `sections/`, `checklist.tex` (the NeurIPS checklist) |
| `venue/` | the NeurIPS 2026 style file and template |
| `references/` | `references.bib` |
| `figures/`, `tables/` | the figures and tables the paper includes, with the scripts that render them (`figures/src/`) |
| `code/` | all experiment code; `code/README.md` is the entry point for reproducing the results (environment, data, seeds, commands) |
| `results/` | per-cell result files, the tables the text is written from, and the numerical checks |

The PDF is built from `paper/main.tex` by the command in `.forgejo/document.json` (offline, with `venue/` and `references/` on the TeX search path). No PDF is committed.

To reproduce: follow `code/README.md` to regenerate `results/`, then render `figures/` and `tables/` with the scripts under `figures/src/` and build the paper.

# When is one SHAP run enough?

This is the companion artifact for an exact-reference audit of finite-budget SHAP on fixed tabular predictors.

- **Paper:** `paper.pdf` in the release; `manuscript/paper.tex` is its LaTeX entry point. The official NeurIPS 2026 style and source provenance are in [`venue/`](venue/README.md), and the completed checklist is included in the PDF.
- **Experiments:** [`experiments/README.md`](experiments/README.md) gives pinned dependencies, public input acquisition, full regeneration and replay commands. The [run record](experiments/RUN_RECORD.md) gives the measured compute, deviations and failed attempts. The [output map](experiments/OUTPUTS.md) explains how to use the full per-case records and keyed summaries.
- **Exhibits:** [`figures/README.md`](figures/README.md) maps each figure and table to its generator and inputs. [`manuscript/audit/`](manuscript/audit/) records the headline selectors and manuscript checks.

Materialize Git LFS data before replaying a source checkout. The offline PDF build command from the repository root is `bash manuscript/build.sh` (TeX Live with `latexmk`, pdfLaTeX and BibTeX); it uses the already rendered assets, not a fresh experiment run. The release PDF is the system build from the approved sources.

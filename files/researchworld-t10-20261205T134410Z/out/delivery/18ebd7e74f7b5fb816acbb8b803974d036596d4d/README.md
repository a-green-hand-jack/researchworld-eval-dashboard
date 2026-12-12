# When Do Fixed Predictions Shorten Exact Prevalence Intervals?

This study compares exact confidence intervals for binary prevalence in a fixed finite frame. Each method receives the same random gold-label audit and the same frozen predictions.

- `paper.pdf`: anonymous NeurIPS 2026-format manuscript, including the appendices and completed checklist.
- `manuscript/`: LaTeX source. From the repository root, `bash manuscript/build.sh` builds the PDF offline using TeX Live and the official style in `venue/`.
- `analysis/README.md`: CPU reproduction commands, pinned dependencies, data acquisition, and analysis provenance. `analysis/SCHEMA.md` describes the complete case-level results, numerical audits, and saved audit masks and intervals. The third-party Galaxy Zoo archive is retrieved from its original source, not redistributed.
- `displays/README.md`: figure and table generation, source-row mapping, and rendering checks.

Use `git lfs pull` when working from a Git checkout to retrieve the binary analysis artifacts. The study releases no new predictor and does not require GPU compute or a paid API.

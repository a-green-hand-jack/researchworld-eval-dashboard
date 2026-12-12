# Few-item prediction of language-model benchmark scores

This package studies a fixed-budget evaluation setting: historical models have complete binary response rows, and each held-out model is scored on only a subset of the items. The target is full accuracy over the archived item columns, not a current leaderboard score. The experiments replay archived responses on CPU; they do not call language models.

## Artifact map

- `manuscript.pdf`: paper and technical supplement, in NeurIPS 2026 main-track format, including the paper checklist.
- `paper/main.tex`: LaTeX entry point. `paper/` holds the manuscript text; `related-work/`, `figures/` and `venue/` supply bibliography and related work, displays, and the official style.
- `analysis/README.md`: start here to obtain the pinned data and rerun the experiments. This path also describes the result files and run conditions.
- `figures/README.md`: display-to-script map and regeneration steps. The manuscript compiles from the delivered displays without rerunning the experiments.

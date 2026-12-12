# figtab-repo

Presentation role: figure and table generators for the paper.

- `code/style.py`: shared style (palette, per-method colour/marker, minimum type size).
- `code/fig_*.py`, `code/tab_*.py`: one generator per delivered figure/table; each reads only
  `experiment-repo` result files (path and commit recorded in the output's sidecar `.txt`).
- `figures/`: vector PDFs; `tables/`: LaTeX (`booktabs`) fragments.

Nothing here is drawn from synthetic stand-ins; figures are built only when the result files exist.

Build: `sh code/build_all.sh EXPERIMENT_REPO_CHECKOUT` regenerates every file in `figures/` and `tables/`. Each output has a sidecar `.txt`
with the experiment-repo commit it was drawn from, the files read, the conditions and the number of seeds per data set.
Delivered files are drawn from experiment-repo `a47e4c8` (final tables, rerun with the fixed selectors; seeds: main 3, ablations 2, OLB and sparse all-targets 1).
Bootstrap bands resample held-out models only (no seed variance). Selector comparisons are drawn only from experiments with identical target sets (`+tgt0.3`, `paired_gap_*`).

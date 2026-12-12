# Manifest: output -> generator -> input -> claim

`make_all.sh RESULTS OUT` regenerates every delivered output. Delivered floats are built from the completed core sweep (paper-repo `dev` 9d36224: 18 cells, 80 instances each). The
within-dataset d-sweep and the yardstick were not run to completion, so Fig 3a uses the cross-dataset fallback and Fig 4 is not drawn.

| Output (in `figures/`) | Generator | Input (`results/`) | Claim | Status |
|---|---|---|---|---|
| `fig1_teaser.pdf` | `src/fig1_teaser.py` | `instance_metrics.csv`, `runs.parquet`, `reference.parquet`, `attribute_names.csv` | intro: one instance + its place in the population | built from the completed core sweep (paper-repo dev 9d36224) |
| `fig2_budget_map_k3.pdf` (k=1: appendix) | `src/fig2_budget_map.py` | `cell_metrics.csv` | C1, C1', C2 | built from the completed core sweep (paper-repo dev 9d36224) |
| `fig3_mechanism.pdf` | `src/fig3_mechanism.py` | `cell_metrics.csv`, `instance_metrics.csv` | C2, C2' | built from the completed core sweep; (a) is cross-dataset because the d-sweep cells are partial (d=8 only) |
| `fig4_yardstick.pdf` | `src/fig4_yardstick.py` | `yardstick_summary.csv`, `yardstick_ratio.csv` | C3 | generator written against the column schema of `scripts/08_summaries.py`; layout checked on a throwaway fixture, not on results (the yardstick jobs have not finished) |
| `fig5_diagnostic.pdf` | `src/fig5_diagnostic.py` | `diagnostic_rows.csv`, `diagnostic_summary.csv`, `stopping.csv`, `cell_metrics.csv` | C4 | built from the completed core sweep (paper-repo dev 9d36224) |
| `tables/table2_main.tex` | `src/tab2_main.py` | `cell_metrics.csv`, `verdicts.csv`, `datasets.csv` | C1 (H1a/H1b) | built from the completed core sweep (paper-repo dev 9d36224) |
| appendix tables 1, 3, 4, per-cell, cost | not yet | `validation.csv`, `instance_metrics.csv`, `diagnostic_summary.csv`, `cell_metrics.csv`, `cost.csv` | C0, C2', C4 | after the main floats |

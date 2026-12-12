# figtab/ — scripts that render the figures and tables

Every exhibit in `paper/figures/` and `paper/tables/` is produced by one script here from `results/` (the analysis delivery). No number is typed by hand.
`sh figtab/make_all.sh` (from the repository root) rebuilds everything (about 4 min: the bootstraps dominate) and runs `check_sizes.py`, which fails if a
figure is wider than 5.5 in or has text below 8 pt.

| exhibit | output | script | reads |
|---|---|---|---|
| Fig. 1 setting and estimators (schematic) | `figures/fig1_setting.pdf` | `fig1_setting.py` | — |
| Fig. 2 headroom of the allocation (a) and where the variance sits (b) | `figures/fig2_headroom.pdf` | `fig2_headroom.py` | `gate.parquet`, `diag_v.parquet` |
| Fig. 3 RMSE ratio vs n, top-k, per suite | `figures/fig3_error_vs_n.pdf` | `fig3_error_vs_n.py R OUT topk main` | `summary/units.parquet`, `best_baseline.parquet` |
| appendix: Fig. 3 with the strongest quartile, top-k and family | `figures/fig_app_error_quartile_{topk,family}.pdf` | `fig3_error_vs_n.py R OUT <protocol> quartile` | same |
| Fig. 4 coverage and width of the 90% intervals | `figures/fig4_coverage.pdf` | `fig4_coverage.py` | `summary/coverage.csv` |
| Table 1 pooled RMSE ratio | `tables/table1_main.tex` | `table1_main.py R OUT main` | `units.parquet`, `best_baseline.parquet` |
| appendix: Table 1 with every baseline | `tables/table_baselines.tex` | `table1_main.py R OUT all` | same |
| Table 2 ablations | `tables/table2_ablation.tex` | `table2_attribution.py` | `units.parquet` |
| appendix: per benchmark | `tables/table_per_benchmark.tex` | `table_per_benchmark.py` | `units.parquet`, `best_baseline.parquet` |

`heads.py` is the aggregation behind Figs. 3 and Tables 1, 2 and the per-benchmark table: the headline is the pooling of analysis' `code/scripts/44_m_endpoint.py`
(exp of the mean over a suite's benchmarks and over n in {50, 100} of 0.5 log of the MSE ratio; the test model, by name, is the resampling unit, joint across the
benchmarks of a suite; the headline rows agree with `summary/m_headline.csv` to the printed digits). The main-text cells are variant `main` (predictor `auto`,
alpha 0.2); the confirmation protocol `family2` reads the `confirm_*` variants; `best_baseline` is the baseline chosen per (benchmark, protocol, split, n) by
source-only inner CV. The strongest quartile is the top 25% of the test models of each split by true accuracy (at least 3). `style.py` fixes the widths
(NeurIPS 2026, 5.5 in), fonts (8 pt smallest), and each method's colour, marker and line style; legend names are the paper's.

Notes: `difficulty_bin` 0 is the hardest fifth (items ranked by ascending source accuracy, `code/bpred/core.py`), Fig. 2b is labelled accordingly. mathtext
subscripts render below 8 pt, so figure text avoids them. Tables set their own type size (`\footnotesize`, 8 pt) and column spacing inside the file; the
caption belongs to the report.

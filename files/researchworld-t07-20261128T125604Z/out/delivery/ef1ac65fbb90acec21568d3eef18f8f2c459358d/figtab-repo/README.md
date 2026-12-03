# figtab-repo

Generators for the paper's figures and tables; the tree under `figures/` is the same as the delivered `figures/` of `paper-repo` (copied to its `dev`). Each script reads the analysis role's result files and writes one vector PDF (figure) or one LaTeX table (`booktabs`, no vertical rules, >= 8 pt).

| Output (in `figures/`) | Script | Reads (experiment-repo `results/`) | Status |
|---|---|---|---|
| `f1_setting.pdf` (F1 schematic; the 0/1 pattern is drawn, not data) | `f1_setting.py` | nothing | done |
| `f2_ess_vs_k.pdf` (F2) | `f2_ess_vs_k.py` | `pooled_mse_ratio_headline.csv` | done; best published (source-only selection: Lasso) thick, other four published methods light |
| `f3_bias_distance.pdf` (F3) | `f3_bias_distance.py` | `per_target.parquet` | done |
| `f4_ranking.pdf` (F4) | `f4_ranking.py` | `rank_sets.parquet`, `pooled_rank.csv` | done (Kendall difference to uniform; top_overlap not drawn) |
| `t1_data_splits.tex` (T1) | `t1_data_splits.py` | `data_summary.csv`, `splits_summary.csv`, `detectability.csv` | done |
| `t2_main_comparison.tex` (T2) and `_full.tex`, `_rank.tex` (appendix) | `t2_main_comparison.py` | `pooled_mse_ratio_headline.csv`, `per_target.parquet`, `pooled_rank.csv` | done |
| `t3_methods_run.tex` (T3, appendix) | `t3_methods_run.py` | `method_runs.csv`, `method_table.csv` | done; published methods ran in all 183 cells (final results) |
| `figA_regime_checks.pdf` (A-F, appendix) | `figA_regime_checks.py` | `top_dose_response.csv`, `near_duplicate.csv` | done |
| `tA_guard2.tex` (A-T, appendix) | `tA_guard2.py` | `guard2_pooled.csv`, `guard3_pooled.csv` | done (D2 and D3 rows) |
| F5 | — | — | dropped (Outline rev. 8): F3 carries the regime claim |

`sh figures/make.sh` regenerates all (RESULTS= results dir; in the delivery `../results`). `figures/common/style.py`: fixed colour/marker per method, venue geometry from `venue.json` (NeurIPS 2026: 5.5 in text width, 7 pt minimum in figures, 8 pt in tables) and a check that fails a figure containing text below that minimum; no Type 3 fonts. F1-F4 PDFs are exactly 396 pt (5.5 in) wide: include at `width=\linewidth`, scale 1.

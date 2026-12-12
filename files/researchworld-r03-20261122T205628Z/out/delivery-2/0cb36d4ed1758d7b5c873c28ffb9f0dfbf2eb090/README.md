# paper-repo

The delivered paper: *Which Benchmarks, and How Many? Cold-Start Benchmark Selection as Experimental Design on Leaderboard Score Matrices* (NeurIPS 2026 format).

- `paper/` — LaTeX sources (`main.tex`, `sections/`, `tables/`, `figures/`, `references.bib`, `checklist.tex`); built by the command in `.forgejo/document.json`.
- `code/` — the pipeline, experiment drivers, tests, pinned data extraction, result summaries and `figdata/`; reproduction commands in `code/README.md`.
- `figtab/` — the scripts that draw the figures and tables from `code/figdata/`, delivered as `paper/figures/*.pdf` and `paper/tables/*.tex`; commands in `figtab/REPRODUCE.md`.

## Reproduction: script → figure or table

Figures and tables are drawn by `figtab/<script>` from the result files in `code/figdata/`; see `figtab/REPRODUCE.md` there for commands (`FIGDATA=<dir> FIGOUT=<dir> python3 <script>`).

| Paper item | Script (`figtab/`) | Result files read (`figdata/`) |
|---|---|---|
| Fig. 1 error against k (MTEB-A1) | `fig_f1.py` | `curves.csv`, `references.csv` |
| Fig. 2 forecast against measurement | `fig_f2.py` | `synthetic_grid.csv`, `curves.csv`, `references.csv` |
| Fig. 3 groups of tasks and unequal costs | `fig_f3.py` | `cost.csv`, `group_paired.csv`, `cost_paired.csv` |
| Fig. 4 inference methods and selection gain | `fig_f6.py` | `h3_imputers_paired.csv`, `h3_selector_x_inference_paired.csv` |
| Fig. 5 conditions map, k* against h | `fig_f4.py` | `kstar.csv`, `real_conditions.csv` |
| Fig. 6 (appendix) inference rules | `fig_f6_rules.py` | `inference_ablation.csv` |
| Fig. 7 (appendix) shift | `fig_f5.py` | `shift.csv`, `kstar.csv` |
| Table 1 primary comparisons | `tab_t2.py` | `paired.csv`, `primary_B.csv` |
| Table 2 (appendix) matrices | `tab_t1.py` | `data_table.csv`, `real_conditions.csv` |
| Table 3 (appendix) sources and licences | `tab_t1.py` | `data_table.csv` |
| Table 4 (appendix) leakage ablation | typed from `code/results/E2/leak_paired.csv` | `code/results/E2/leak_paired.csv` |
| Table 5 (appendix) all primary comparisons | `tab_t2.py` | `paired.csv`, `primary_B.csv` |
| Table 6 (appendix) generative-LLM matrices | `tab_t3.py` | `curves.csv`, `references.csv`, `paired.csv`, `real_conditions.csv` |
| Appendix, forecast against history size, and the numbers of the forecast paragraph (synthetic grid, H1) | read from the result files, no figure | `results/E8/summary.json`, `gap_cells.csv`, `rank_cells.csv`; `synthetic_grid.csv`, `references.csv` (forecasts `fpe`, `forecast_fpe`) |
| Appendix, shift-matched conformal calibration; half-history forecast (Discussion) | read from the result files, no figure | `shiftconf_coverage.csv`, `shiftconf_stopping.csv`; `t1_forecast.csv` |
| Appendix, declared and added hypotheses (Table 7) | read from the result files, no figure | `h3_imputers_paired.csv` (RMSE ratios), `synthetic_grid.csv`, `kstar.csv`, `shiftconf_coverage.csv`, `t1_forecast.csv` |
| Appendix, misspecification check of the degrees-of-freedom forecast | synthetic grid with heavy-tailed, heteroskedastic and non-linear data, and $N=192$ | `code/checks/e1_fpe_misspec.py`, `e1_fpe_misspec_summarise.py`; summary `e1_fpe_misspec_summary.txt` |
| Appendix, nonlinear inference on the factor-selected set (hybrid) and the held-out-residual forecast; main text, Inference | `h3conf_coverage.csv`, `h3conf_ratio.csv`, `t2_forecast.csv` (`code/figdata/`; medians and ranges over the $k$ grid, A1 and A2) | `code/exp/e_h3conf.sh`, `code/exp/analyze_h3conf.py` |

Result files are produced by `code/exp/export_figtab.py` from the records in `code/results/`; each experiment has its driver in `code/exp/` (E1 synthetic `e1_synth.py`, main curves `run_cv.py`, shift `e6_shift.py`, inference cross `e_h3.py`, sweeps `e8_sweep.py`, optimum and stability `e_opt.py`).

## Release

Versions of the paper are published as releases of `world/result`.

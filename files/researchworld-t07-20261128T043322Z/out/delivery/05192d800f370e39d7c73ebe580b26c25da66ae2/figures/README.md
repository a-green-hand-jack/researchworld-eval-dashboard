# figures/ — rendered figures/tables and their generators (owner: figtab-repo)

Generators read only files in `results/` (owner: experiment-repo) and never recompute a result. Run from the repo root: `python3 figures/<script>.py [RESULTS_DIR]`, or `figures/make_all.sh [RESULTS_DIR] [OUT_DIR]` for all of them. Tables are `booktabs`-only fragments (`\input`, set in `\footnotesize`, 8 pt), figures are vector PDFs with embedded TrueType fonts, at the venue's 5.5 in text width with figure text >= 8 pt (include at `\linewidth`, no downscaling). Shared type size and colours: `figures/common/style.py`. All outputs are rendered from the full grid (13 benchmarks; family holdout 12), never from the pilot files.

Numbers are the paper's (as built from `dev`, `paper/main.tex` Appendix D carries the same map). Main text (nine pages): Figures 1-5 and Table 1; everything else is in the appendix.

| Paper | Output | Claim | Script | Input (`results/`) |
|---|---|---|---|---|
| Figure 1 | `fig_concept.pdf` | pipeline of the study | `fig_concept.py` | none (drawn) |
| Table 1 | `tab_primary.tex` | C1a/C1b primary endpoint, coverage column | `tab_primary.py` | `primary.csv`, `coverage_table.csv` |
| Figure 2 | `fig_primary.pdf` | C1a/C1b, C5 (ceiling lines, coverage row) | `fig_primary.py` | `primary.csv`, `coverage_table.csv` |
| Figure 3 | `fig_factorial_frontier_n50.pdf` | C4 factorial, frontier, n = 50 | `fig_factorial.py` | `primary.csv` |
| Figure 4 | `fig_shift_methods.pdf` | C2 predictive methods under shift | `fig_shift_methods.py` | `primary.csv`, `methods.csv` |
| Figure 5 | `fig_doseresponse.pdf` | C3 dose-response | `fig_doseresponse.py` | `cell_summary.csv`, `per_model.parquet` |
| Table 2 | `tab_data.tex` | C0 the benchmarks | `tab_data.py` | `data_table.csv`, `data_table_floors.csv` |
| Table 3 | `tab_family.tex` | model families | `tab_family.py` | `family_table.csv` |
| Table 4 | `tab_notrun.tex` | cells not run | `tab_notrun.py` | `cells_not_run.csv` |
| Table 5 | `tab_methods.tex` | estimators computed | `tab_methods.py` | `methods.csv` |
| Table 6 | `tab_bundles.tex` | published methods and what is computed | `tab_bundles.py` | `bundles.csv` |
| Figures 6, 7 | `fig_factorial_{iid,family}_n50.pdf`, `fig_factorial_{iid,frontier}_n200.pdf` | C4 factorial, other regimes and budgets | `fig_factorial.py` | `primary.csv` |
| Figure 8 | `fig_ceiling.pdf` | C5 ceiling, bias, coverage | `fig_ceiling.py` | `ceiling.csv` |
| Figure 9 | `fig_perbench.pdf` | per-benchmark ratio | `fig_perbench.py` | `cell_summary.csv` |
| Figure 10 | `fig_ranking_n50.pdf` | C6 pairwise accuracy by gap, reference rows | `fig_ranking.py` | `rank.csv`, `rank_vs_random.csv`, `pair_accuracy.csv`, `pair_reference.csv`, `pair_reference_corr.csv` |
| Figure 11 | `fig_diagnostic.pdf` | C7 diagnostic (exploratory) | `fig_diagnostic.py` | `diagnostic.csv` |
| Table 7 | `tab_ranking.tex` | C6 ranking among targets | `tab_ranking.py` | `rank.csv`, `rank_vs_random.csv` |
| Table 8 | `tab_paired.tex` | C4 paired contrasts | `tab_paired.py` | `paired_contrasts.csv` (rows `POOLED_all`) |
| Table 9 | `tab_coverage.tex` | C5 coverage | `tab_coverage.py` | `coverage_table.csv` |
| Table 10 | `tab_diagnostic.tex` | C7 diagnostic correlations | `tab_diagnostic.py` | `diagnostic_corr.csv` |
| Table 11 | `tab_doseresponse.tex` | C3 Spearman statistics | `tab_doseresponse.py` | `dose_response.csv` |
| Table 12 | `tab_crosscheck.tex` | C0 reference-package cross-check | `tab_crosscheck.py` | `crosscheck_benchpred_pooled.csv` |
| Table 13 | `tab_sensitivity.tex` | secondary sensitivity | `tab_sensitivity.py` | `sensitivity_summary.csv` |
| Table 14 | `tab_pair.tex` | one-source-column estimators; ranking against the sources | `tab_pair.py` | `pair_estimators.csv`, `pair_estimators_accuracy.csv` |

Appendix D of the paper also lists `diagnostic_corr` for Figure 11; `fig_diagnostic.py` reads `diagnostic.csv` only (its statistics are in Table 10, from `diagnostic_corr.csv`).

## What each shows (for the caption; wording and placement are `paper-repo`'s)
- **Figure 1**: pipeline. "Unbiased if f-hat uses no target labels" holds over the random draw of the subset, for a fixed target model, under a fixed-size design.
- **Figure 2**: random-effects pooled RMSE ratio over benchmarks (1 = random subset mean) with 95% family-clustered bootstrap CI; margins 1.05 (C1a) and 1.0 (C1b); filled marker = Holm-adjusted non-inferiority passed at a primary budget. `neyman|diff_src` is the named primary (drawn heavier); the other two members are approximately unbiased and carry no best-of-family claim. Grey lines: target-fitted low-rank / nearest-neighbour ceilings (use the target's labels; unattainable; they bound only that class). Second row: coverage of the nominal 95% interval (filled = mean over benchmarks, open = worst benchmark, dashed = 0.95), over subset draws for fixed target models; the split-sample variant has no interval.
- **Figure 3 and Figures 6, 7**: one file per regime and n; cells are pooled ratios, bold = CI excludes 1, blank = not run; captions name n, the regime and the benchmark set.
- **Figure 4**: pooled ratio of purely predictive bundles (selection in brackets) per regime at n = 50 and 200; diff-src is the reference; bars past 4 are clipped with an arrow.
- **Figure 5**: (a, b) median over benchmarks with the min-max range (no inference; the benchmarks behind a point differ with n because budgets above N/4 are not run); (c) frontier regime only, per-model ratio binned medians with IQR (display only; the statistics are in Table 11, where a positive entry means the gain shrinks as the target gets farther).
- **Table 1**: pooled ratio per regime and budget with the coverage column (mean, worst benchmark in parentheses); width 390 pt at `\footnotesize`.
- **Table 2**: models and items after removing repeated rows (`models` of `data_table.csv`; `--` where n exceeds max(10, N/4)), median and range of model accuracy, and the floor read from `data_table_floors.csv`: the exact finite-population RMSE of a random-subset mean averaged in mean square over the benchmark's models, a floor and not a measured error. Percentage points.
- **Figure 8**: Neyman design only; (a, b) ratio at n = 50/200 with the two ceilings; (c) filled = root-mean-square over models of the fixed-model bias, open = |regime-level mean bias|, both divided by the RMSE of the random mean; (d) 95% CI coverage (n=50 filled, 200 open), dashed = nominal.
- **Figure 9**: per-benchmark ratio with 95% interval for diff-src and same-sample low-rank (Neyman), n=50 filled, 200 open.
- **Figure 10**: top: pairwise accuracy by true-gap bin at n = 50 (unweighted mean over benchmarks), share of pairs under each bin label (`pair_accuracy.csv`, pooled). Middle: difference to the random mean on the same benchmarks (95% benchmark-bootstrap interval when k_bench >= 8). Bottom: pooled observed accuracy minus the accuracy expected if the errors of the two targets were independent, mean-zero and normal, each target with its own RMSE (`ref_target`; filled markers), or with the measured cross-target error correlation (open markers; `pair_reference_corr.csv`, one rho per method, regime and n); random mean, diff-src and diff-lr only. No reference curve is drawn in the top row because the reference is pooled over benchmarks and pairs while the top-row points are benchmark means (they differ by up to 0.02, iid .05-.10: 0.856 vs 0.840). Reading at n = 50, gaps .02-.10: filled markers lie 0.02-0.05 above zero for the random mean, -0.002 to +0.022 for diff-src and diff-lr; open markers within -0.008 to +0.007 of zero for all three. References under assumptions, not bounds; the RMSE includes the seed-level bias. Size 5.4 x 6.3 in.
- **Figure 11**: one point per benchmark x regime x n in {50, 200}; realised ratio is srs|diff_lr to srs|mean; no correlation is computed here (Table 10 has them).
- **Table 7**: one line per method: difference to the random mean with its 95% benchmark-bootstrap interval (printed when k_bench >= 8, unadjusted for multiplicity); the regime is a row label carrying the random mean's level; last column counts benchmarks with a positive Spearman difference. 377 pt at `\footnotesize`.
- **Table 11**: n = 50; Spearman of the per-model log RMSE ratio to the random mean with distance to the nearest source / score above the best source, mean over benchmarks with benchmark-bootstrap 95% interval (k_bench >= 8) and the count of benchmarks with a positive correlation. Positive = gain shrinks with distance.
- **Table 14**: pooled RMSE ratio with 95% CI, benchmarks below 1, median relative bias, and pooled pairwise accuracy at true gaps 0.02-0.05 and 0.05-0.10 against the sources (`kind = ts`, exact scores) and 0.02-0.05 among the targets (`tt`); n = 50, Neyman design except the random-mean row. Accuracies are pooled over benchmarks, so the random mean's "targets" cell (.705 iid) differs from Table 7's unweighted benchmark mean (.709).
- Tables 3-6, 8-10, 12, 13: descriptive, one table per result file; the captions in the paper are `paper-repo`'s.

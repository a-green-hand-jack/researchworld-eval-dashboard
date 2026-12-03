# Results: what each file is, and the comparisons declared before they were read

Owner: `experiment-repo`. Every file here is a copy of an output of the scripts in `code/` (the commit is named in each table note). No number in the paper comes from another source.

## Declared before the common-target comparisons were computed (2026-11-30, before any run of them)

This note is committed before the comparison below is run; the commit time is the declaration.

Disclosure first: the pilot summaries of the one-draw MTEB run (`summary_primary_*.csv`, mean over the unrevealed tasks) were read before any of the declarations here. They showed facility and k-medoids ahead of random at small k, aopt and pivoted QR behind it, and ridge and kNN as the strongest predictors. These declarations were fixed afterwards, with that knowledge; the comparisons below are the confirmatory test of those pilot readings on new draws and the same protocol, not a fresh finding.

Why common targets. A selector reveals a different set S, so the mean error over unrevealed tasks compares different target sets. Errors are therefore compared on the tasks that neither arm revealed (`analyze.py common`): RMSE on those tasks, selector minus random, per model, averaged over the 100 random draws per model and over seeds.

Primary family (MTEB primary block, 95 models x 188 tasks, 5 seeds x 5 outer folds, 100 random draws):
- selectors: facility, kmedoids, pivqr, aopt, each against random;
- predictors: ridge and knn (the two predictors that are tuned by the same inner CV and had the lowest pilot error);
- k in {1, 2, 3, 5, 8, 12, 20}, the k values of Brief H1 (k grid fixed there, not by the pilot);
- 4 x 2 x 7 = 56 comparisons. Two-sided bootstrap p-values (2000 draws over models, percentile method, p = 2 min(P(d <= 0), P(d >= 0))), Holm-adjusted over the 56. Reported: mean difference, 95% percentile CI, adjusted p.

Secondary (exploratory, labelled as such): the other predictors (mean_of_revealed, pair_best, lowrank), k in {4, 6, 10, 15, 30, 40, 60, 80}, the sparse-history protocol at rho in {0.3, 0.6}, and the Open LLM block. Exploratory results are not used for a claim without a new declaration.

Rule for claims: a selection effect is claimed for a (selector, predictor, k) cell only if its Holm-adjusted p < 0.05 and its CI excludes 0; a cell with CI including 0 is reported as no detectable difference, not as equality.

Declared not used: no result in this folder is used to choose the family above after it was computed.

## Files

Every CSV here is a copy of an output of `code/` (commit of the scripts: see `code/README.md`, "Provenance of the outputs"). The raw per-seed CSVs and the per-task `.npz` files are not committed (sizes and sha256 in `raw_outputs_sha256.txt`).

| File | From | Note |
| --- | --- | --- |
| `summary_rnd20_{rmse,spearman,paired_vs_random}.csv` | `analyze.py protocol_rnd20.csv rnd20` | primary MTEB, 20 draws per fold: mean error by selector, predictor and k; paired differences |
| `common_rnd20.csv` | `analyze.py common rnd20 pertask_rnd20_s*.npz` | selector minus random on common targets; the primary family (56 cells, `family` = primary, Holm over them) |
| `summary_primary_{rmse,spearman,paired_vs_random}.csv` | one-draw pilot run (earlier) | pilot summaries; read before the declaration, exploratory |
| `check_frozen_vs_rnd20.txt` | `check_frozen.py` | one-draw run against the 20-draw run: non-random rows and draw-0 random rows identical |
| `summary_rank_rnd20_*.csv`, `common_rank_rnd20.csv` | `run_protocol.py ... rank`, `analyze.py` | robustness: rank (normal-score) normalisation, same family and Holm |
| `summary_temporal_rnd20_*.csv`, `common_temporal_rnd20.csv` | `run_protocol.py ... z time`, `analyze.py` | robustness: last 20% of models by release date (19 test models); exploratory |
| `summary_sparse_rnd20_*.csv`, `common_sparse_rnd20.csv` | `run_sparse.py`, `analyze.py` | sparse-history protocol, rho in {0, 0.3, 0.6}; common targets per rho; exploratory |
| `summary_olb_grouped_pt_*.csv`, `matched_olb_grouped_pt.csv` | `run_protocol.py ... olb "Base Model" 1`, `analyze.py` | Open LLM block, family-grouped folds, 4,476 models, six benchmarks; matched-target comparison per task; k <= 4 informative |
| `summary_olb_ungrouped_pt_*.csv`, `matched_olb_ungrouped_pt.csv` | `run_protocol.py ... olb none 1`, `analyze.py` | Open LLM block, ungrouped folds, as above |
| `e1_grid.csv` | `e1_grid.py`, `e1_merge.py` | synthetic grid (no real data), 5,760 cells: N in {80, 188} x spectrum x coherence x M x sigma x k x selector; per cell the simulated error, its Monte Carlo SE, and the three predictions (formula, formula + closed-form B(M), formula + measured basis) with the gap to each |
| `e1_grid_summary.txt` | `e1_merge.py` | E1 summaries: within-tolerance counts by selector, the H5b criterion by N, failing cells by M, measured/closed basis ratio by selector, M and k |
| `e1_failing_cells.csv` | `e1_merge.py` | every cell outside 10% under the closed form, for aopt, pivqr and random (836 rows) |
| `e2_structure.txt` | `e2_structure.py` | dense MTEB block (95 models x 188 tasks, z-scored): top singular-value shares, participation ratio, held-out rank curve |
| `theory_check_out.txt` | `theory_check.py` | synthetic leverage check (no real data): true and estimated basis, coherent and incoherent; decomposition of the estimated-basis error; training-size scan |

Random draws: the analysis reads the draws as the random reference (100 per model over seeds in the primary MTEB run).

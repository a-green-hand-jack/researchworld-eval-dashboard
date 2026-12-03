# Code and outputs

Scripts are in `src/`; each writes the files listed below to `/hutian/work/results` (results) or `/hutian/work/data`
(derived data). Paths are as the scripts write them. All random generators are seeded; the bootstrap uses seed 12345
and 2000 draws everywhere.

## Data

| script | writes |
|---|---|
| `build_mteb_matrix.py` | `data/mteb_long.parquet` (one row per model and task), `data/mteb_wide.parquet` (models x tasks, NaN where not run) |
| `mteb_task_types.py` | `data/mteb_task_types.csv` (task to family, from the pinned `mteb` source) |
| `model_dates.py` | `data/mteb_model_dates.csv` (release date per model, for the temporal split) |
| `build_cost_matrix.py` | `data/mteb_cost_block.parquet` (evaluation_time per cell), `data/cost_per_task.csv` (median seconds per task) |

## Main protocol (selectors x predictors x k, leave-model-out)

| script | writes |
|---|---|
| `run_protocol.py` | `protocol_<tag>.csv` (one row per seed, fold, selector, k, predictor, held-out model) and `pertask_<tag>_s<seed>.npz` (per-task squared errors) |
| `run_sparse.py` | `sparse_<tag>.csv` (sparse-history rows) |
| `analyze.py` | `summary_<tag>_rmse.csv`, `summary_<tag>_spearman.csv`, `summary_<tag>_paired_vs_random.csv`; `analyze.py common\|matched <tag> <npz...>` writes `common_<tag>.csv` / `matched_<tag>.csv` (the earlier target-matched comparison of the protocol runs; superseded for question 1 by `common_targets.py`); `common` is the per-task intersection estimator (both arms scored on the tasks neither revealed; the primary MTEB family and, as `analyze.py common helm <pertask_helm_s*_s*.npz>`, the same estimator on HELM Lite, `common_helm.csv`); a draw whose two arms share no unrevealed task is skipped, and `share_draws_used` gives the share of draws kept (below 1 only at HELM k >= 6) |
| `check_frozen.py` | `check_frozen_vs_rnd20.txt` (20-draw run against the one-draw run on the draw-independent rows) |

## Question 1: error(k) on a common target set (`common_targets.py`, `common_targets_summary.py`)

- `common_targets.py <mode> <seed>` writes `common_<tag>_s<seed>.csv` (one row per fold, model, selector, predictor, k,
  with the RMSE over the fold's targets). Mode `all`: 40 random targets per fold, pool = the other tasks. Mode
  `family:<name>`: the targets are the family, pool = the other families. Seeds 0–4 for `all`; seeds 0–4 for the
  families Retrieval, Classification and ClusteringFast (the three largest families with a meaningful pool).
- `common_targets_summary.py <mode>...` writes `common_<tag>_curve.csv` (one row per mode, selector, predictor, k:
  `n_models`, `rmse`, `ci_lo`, `ci_hi`) and `common_<tag>_kfrac.csv` (one row per mode, selector, predictor, gap
  fraction 0.50/0.75/0.90: `k_first`, `k_ci_lo`, `k_ci_hi`, `n_boot_not_reached`). `k_first` is the first grid k at or
  below global mean − f (global mean − floor). `tag` is `all` or `family_<name>`.
  The random reference is the `random` rows (per fold, 20 draws, each with its own tuned hyperparameters).

## H2c: selector rank sweep (`selector_sweep.py`)

- `selector_sweep.py <seed>` writes `common_sweep_s<seed>.csv` (one row per fold, model, selector `aopt_r<r>` or
  `pivqr_r<r>`, predictor, k), r in {2, 3, 5, 8}; the r = 5 rows are checked against `common_all_s<seed>.csv`
  and the run stops if they differ. The random reference is the `random_d<j>` rows of `common_all_s<seed>.csv`.

## H3: inference comparison and the H2 leverage contrast (`h3_inference.py`, `h3_summary.py`)

- `h3_inference.py <seed>` (seeds 10 to 14, the H2 family folds, targets, pool, rank and inner folds) writes
  `h3_s<seed>.csv`, one row per fold, model, selector (`S1`, `aopt`), predictor (`fa` ours, `mean`, `pair_best`, `ridge`,
  `knn`, `lowrank`, `shrunk`, `gbm`), k: `rmse`, `spearman`, `pair_acc` (pairwise accuracy of which history models the
  model beats), `inner_rmse` (history-only error used to choose a class's rival), `hp`. It checks its S1 rows of `fa` and
  `ridge` against `h2_family_s<seed>.csv` and prints the largest difference.
- `h3_summary.py` writes `h3_tests.csv` (family H3: 5 classes x 3 metrics, rival chosen per seed, fold and k by inner
  CV; exploratory by k and by predictor; and the leverage contrast `aopt` minus `S1` and minus random at k = 1 to 3 for
  fa, ridge, knn); `h3_summary.txt` is the report. Margins and the outcome rule are those of idea-repo
  `method_and_theory.md` sec. 4 (H3).
- `h3_shrunk_grid.py <seed>` (exploratory) reruns the H3 shrunk class with lam extended to 1e-3 and 1e-1 (the declared
  grid's inner-CV choice is its lowest value, lam = 1), same folds and S1 selection; `h3_shrunk_grid.py summary` writes
  `h3_shrunk_grid_s<seed>.csv` and `h3_shrunk_grid_summary.csv` (fa minus the extended-grid shrunk class, per k).

## Question 2: forecast vs measured error on the dense block (`forecast_dense.py`)

- writes `forecast_dense.csv` (per history size M = 30, 60, 94 and selector: measured RMSE with CI, forecast RMSE,
  relative gap, floor rows, the H1 flag) and `forecast_dense_rank.csv` (the PPCA BIC rank per held-out model and M,
  logged as a diagnostic; the analysis uses r = 5).

## Question 3: cost (`build_cost_matrix.py`, `cost_aware.py`, `cost_summary.py`)

- `cost_aware.py <seed>` writes `cost_s<seed>.csv` (cost-aware selectors aopt_cost, facility_cost, cheap, and random,
  with cumulative cost of the revealed set, per fold, model, predictor, k).
- `cost_summary.py` writes `cost_curve.csv` (RMSE against k, with mean cumulative cost) and `cost_matched.csv` (RMSE at
  matched cumulative cost, per fold: the largest k within each budget). It replays the cost-blind selectors of
  `common_targets.py` to get their cumulative cost and checks the replay against the stored RMSE.

## Question 4: coverage and stopping (`coverage_stop.py`, `coverage_summary.py`)

- `coverage_stop.py <seed> <kfold|time>` writes `coverage_s<seed>_<split>.csv` (per held-out model, selector, k:
  coverage of the model-based and split-conformal intervals), `width_s<seed>_<split>.csv` (interval widths, conformal
  half-width, RMSE estimates per fold) and `stop_s<seed>_<split>.csv` (k chosen by the model-based and conformal rules,
  and the first k reaching the tolerance, per fold and selector).
- `coverage_summary.py` writes `e8_coverage.csv` (one row per split, selector, k: coverage with bootstrap CI over
  models, widths) and `e8_stop.csv` (one row per split, seed, fold, selector).

## Synthetic checks (no real data)

| script | writes |
|---|---|
| `theory_check.py` | stdout, saved as `theory_check_out.txt` (leverage formula, estimated-basis decomposition, training-size scan) |
| `e1_grid.py <spectra> <N-list>` | `e1_grid_<spectra>_N<N-list>.csv` and `_summary.txt` (one job per spectrum and N) |
| `e1_merge.py` | `e1_grid.csv`, `e1_grid_summary.txt`, `e1_failing_cells.csv` (all cells, merged) |
| `e2_structure.py` | `e2_structure.txt` (singular-value shares, participation ratio, held-out rank curve of the dense block) |
| `h5a_known.py` | `h5a_known_N80.csv`, `h5a_known_N80_summary.txt` (H5a at N = 80, true basis, 20 reps per cell) |
| `h5b_fresh.py <spectra> <N> [reps]` | `h5b_fresh_<spectra>_N<N>.csv` (H5b' on a fresh grid, 20 reps, one job per N and spectrum group); with `reps` = 100, `h5b_rep100_<spectra>_N<N>.csv` (same seeds, more replicates to shrink the Monte Carlo error of the simulated values); `h5b_fresh_summary.py [prefix]` merges them (`h5b_fresh` or `h5b_rep100`) with the pass rule, the share expected under Monte Carlo error, and the failing cells |

## HELM Lite block (second real matrix, experiment-repo#6)

| script | writes |
|---|---|
| `helm_matrix.py` | `helm_wide.csv` in `/hutian/work/data` (91 models x 10 scenario metrics, Accuracy table of v1.13.0 core scenarios) |
| `helm_s1.py <seed>` | `helm_s1_s<seed>.csv` (S1 Bayesian greedy with its predictors on the common targets; exploratory) |
| `helm_summary.py` | `helm_diff.csv`, `helm_curves.csv`, `helm_all_curve.csv`, `helm_all_kfrac.csv`, `helm_summary.txt` |
| `helm_rank.py <seed>` | `helm_rank_s<seed>.csv` (aopt and pivqr at r = 2 and 3, common targets, same folds and draws as r = 5; exploratory, added after the first HELM results) |
| `helm_rank.py summary` | `helm_rank_diff.csv` (selector minus random at every r, with bootstrap intervals over models) and the printed table `helm_rank_summary.txt` |
| `analyze.py common helm <pertask_helm_s*_s*.npz>` | `common_helm.csv`: intersection estimator on the HELM complement runs (the like-for-like reading of the MTEB primary; `diff_common_vs_random`, bootstrap interval over models, unadjusted for HELM) |
| `mteb_common_diff.py` | `common_all_diff.csv` (selector minus random on the MTEB common targets, design `common`, from `common_all_s<seed>.csv`; the same paired estimates as `helm_diff.csv` for MTEB) |

## Shared modules

- `common.py`: data blocks, selectors (random, facility, kmedoids, pivqr, aopt), predictors (ridge, knn, lowrank
  fold-in), metrics. `predict_lowrank` is the fold-in used by the paper's method.
- `e1_grid.py` also defines `basis_closed_form` (the basis term B(M)), used by `forecast_dense.py` and `coverage_stop.py`.

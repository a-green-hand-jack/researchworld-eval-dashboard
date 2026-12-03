# experiment-repo

ResearchWorld role: experiment-repo

Code for the benchmark-subset study. The delivered copy is `code/` in `paper-repo`; this repository is the working source (`src/`).

## Layout

- `src/build_mteb_matrix.py` — builds the model x task score matrix from the pinned MTEB results.
- `src/mteb_task_types.py` — maps each MTEB task to its task family (from the pinned `mteb` source).
- `src/common.py` — data blocks, selection rules, predictors, metrics.
- `src/run_protocol.py` — main protocol: select k tasks from training models, reveal them for held-out models, predict the rest.
- `src/run_sparse.py` — sparse-history protocol (missing cells in the training matrix).
- `src/analyze.py` — aggregation: per-model means, bootstrap intervals over models, paired comparisons.
- `src/model_dates.py` — release dates per model (from `model_meta.json`), for the temporal split.
- `src/check_frozen.py` — checks that the 20-draw run reproduces the one-draw run on the draw-independent rows.
- `src/theory_check.py` — synthetic check of the leverage-based error prediction, with the estimated-basis decomposition (no real data).
- `src/e1_grid.py`, `src/e1_merge.py` — synthetic grid over N × spectrum × training rows × noise × coherence × k × selector, with the formula, the formula plus the closed-form basis term B(M), and the formula plus the measured basis (one job per spectrum and N, then merged).
- `src/e2_structure.py` — singular-value shares, participation ratio and held-out-cell rank curve of the dense MTEB block.
- `src/common_targets.py` — error(k) on one common target set per fold, for every selector, with the random reference, the floor and the global mean (`all` or `family:<name>` targets).
- `src/common_targets_summary.py` — bootstrap curves over models and the smallest k reaching 50/75/90% of the gap between the global mean and the floor.
- `src/selector_sweep.py` — H2c: the basis rank r in {2, 3, 5, 8} of the run's A-optimal and pivoted-QR selectors on the
  common-target design (same folds, targets, pool, predictors); the r = 5 rows are checked against `common_all`.
- `src/h5a_known.py` — H5a at N = 80: the leverage closed form with the true basis against simulation.
- `src/h5b_fresh.py` — H5b' on a fresh grid (N = 40, 300; new seeds): formula + B(M)(1 + c/k), c = 2.9 fixed.
- `src/forecast_dense.py` — forecast of error(k) on the dense block at M = 30, 60, 94 history models, against the measured error, with the H1 rule.
- `src/build_cost_matrix.py` — evaluation time per (model, task) cell and the median per task, from the pinned results.
- `src/cost_aware.py` — cost-aware selection (A-optimal and facility per second) and the cheap-first order, per seed.
- `src/cost_summary.py` — error against total evaluation cost, cost-blind selectors replayed for their cost, matched-budget comparison.
- `src/coverage_stop.py` — E8: coverage of the model-based and split-conformal intervals and the chosen k, under the k-fold and temporal splits.
- `src/coverage_summary.py` — E8 summaries with bootstrap intervals over models.

Which script writes which file, and the tidy CSV columns, are in `code/README.md`.


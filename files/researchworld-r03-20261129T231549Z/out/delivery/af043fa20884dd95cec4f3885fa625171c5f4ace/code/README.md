# Code and reproduction note

All analysis code of the paper, and what is needed to rerun it. The scripts are in this directory. They write their results (CSV, and per-task errors as `.npz`) to a work directory (`/hutian/work/results`); the tables and figures use copies of the CSV outputs in `results/`, named in the mapping below.

## Environment

- Python 3.11.2 (CPython), CPU only; no GPU and no network access is needed once the data below are in place.
- Packages, as used for the runs: numpy 2.4.6, pandas 3.0.6, scikit-learn 1.9.1, scipy 1.17.1, pyarrow 26.0.0 (parquet I/O).
- `mteb` 1.18.0 (wheel `mteb-1.18.0-py3-none-any.whl`, sha256 `64ba23e422bea411860ea70010fdb082a57af32dc06412849ca1b69937cb40d1`), used only to map MTEB task names to task families. The wheel is unpacked (not installed) under `/hutian/work/mteb118/`.
- Install: `pip install numpy==2.4.6 pandas==3.0.6 scikit-learn==1.9.1 scipy==1.17.1 pyarrow==26.0.0`.
- Hardware used: 2 vCPUs and 4 GB memory per job, several jobs in parallel on a shared host.

## Data (pinned versions)

1. **MTEB results (primary).** `https://github.com/embeddings-benchmark/results`, commit `6dabbcc68c28ea5f180ce7df79347b3ca9cc6383` (2026-03-31), licence CC0-1.0. Clone with a blob filter, then `git checkout 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383`. The scripts read `results/<model>/<revision>/<task>.json` from `/hutian/data/mteb-results/results`. The commit has 548 model directories.
2. **Open LLM Leaderboard contents (generative-LLM check).** Hugging Face dataset `open-llm-leaderboard/contents`, revision `9c09a7cae43334062a82cb164f2ef255013dafa2` (last modified 2025-03-20), file `data/train-00000-of-00001.parquet`: 1,109,997 bytes, sha256 `f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5`, 4,576 rows. Download the file from `https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet`, check the sha256, and save it as `/hutian/data/olb_train.parquet`. The dataset card gives no licence; the leaderboard's per-model licence column is not the dataset licence.
3. **HELM Lite v1.13.0 (second matrix).** `https://storage.googleapis.com/crfm-helm-public/lite/benchmark_output/releases/v1.13.0/groups/core_scenarios.json` (release v1.13.0, 2025-01-10, as `data.md` pins it), downloaded on 2026-11-30 to `/hutian/work/data/helm/core_scenarios.json`, sha256 `4ad809bc2138e22252e0c8b2501981ee2661b34be7bee9b66b209ab86264bcab`. The `Accuracy` table has 91 models and ten scenario metrics; `common.py` keeps the 90 complete cases (Phi-3 (7B) has no GSM8K value) and writes nothing back. The licence of each scenario's source data was not checked item by item (`data.md`); the evaluation code is Apache-2.0.

**Access.** The analyses read only the pinned sources above and the derived files built from them. No script in this directory reads the study that the objective names as not to be accessed, or any page that discusses it. This statement covers the runs and the files they read. The literature searches were made by the idea role. Its search log is `positioning/search_log.md` in idea-repo (commit `c3832b7`), checked for this statement: the idea role opened no page (no fetch tool was called) and recognised no returned title as a study of the question. The identity of the reserved study was not given to that role, so this rests on titles and abstract snippets and cannot rule out that a returned item is the study or cites it. The report role did not search for the question and, by its own account (paper-repo#19), opened no page about it. Its only reading outside the study's data was the check of the 29 entries of `paper/references.bib` by arXiv id, DOI or publisher page, at abstract, introduction and setup level (for Ruan et al. 2024 and Sloth, those three parts only), and one search-tool title lookup for Elahi et al. (2016). The agent that made the check was told to stop and report on meeting a study of predicting a new model's scores on the remaining benchmarks from a few selected ones, or a page discussing one; it reported none. The report role keeps no record of other pages opened, so this covers the pages it reports and no others, and its check notes are not in a repository, so a reader cannot check them here.

Derived files written by the scripts (not committed; regenerate them):
- `/hutian/work/data/mteb_wide.parquet` (models x tasks), `mteb_long.parquet`, `mteb_models.csv`: from `build_mteb_matrix.py`.
- `/hutian/work/data/mteb_task_types.csv`: from `mteb_task_types.py`.
- `/hutian/work/data/mteb_model_dates.csv` (model, release date): from `model_dates.py`, which reads `release_date` from each revision's `model_meta.json`. Used only by the temporal split.

sha256 of these derived files as they stand in `/hutian/work/data` (checked 2026-11-30; the matrix builders are the committed scripts of commit `36e66e0`, unchanged since): `mteb_wide.parquet` `a127bbab7c72ee1d8968ac8b6cbc1f9d774648d206f8115b5a795ae1d095287c`; `mteb_long.parquet` `f1d0f7755cab3514c4ddd4f5165c9dda41fc951b461a39de10a5c0512f3a30e8`; `mteb_task_types.csv` `c5e31134f378e7abfe968bc4215eefccfb0d9fa56787943b5f65af4e6ab79497`; `mteb_models.csv` `e433a8756bfe09e8bd727e3a5b71e4b700d854fc31520f65011cfff41d9fe788`; `mteb_model_dates.csv` `ed40a0e076f71fd9156efd3908cd5ebff10378d3e35f7542bdcb30a961355019`. A rebuild that gives other checksums has changed the data, and the results must then be rerun.

Paths are absolute constants: `WIDE`, `FAMILY`, `OLB` in `common.py`, `SRC` in `build_mteb_matrix.py` and `mteb_task_types.py`, and `OUT` in `run_protocol.py`, `run_sparse.py`, `analyze.py`. The scripts also insert `/hutian/repo/src` into `sys.path`. Edit these to your layout, or create the directories above.

## Data preparation rules (fixed before any error was computed)

- **One revision per model:** the revision directory holding the most task files (ties: lexicographic).
- **Split per task:** `test` if present, else `validation`, else `dev`; other splits are dropped.
- **Task score (aggregation rule):** the mean of `main_score` over the subsets of that split (MTEB's convention for multi-subset tasks). Scores stay on each task's own metric scale; cross-task comparisons are on the z-scale (below).
- **Primary block (MTEB, peeling rule, `complete_block` in `common.py`):** keep the tasks with at least 100 observed models; then repeatedly remove one line. The candidate row is the model with the largest share of missing cells among the current tasks; the candidate column is the task with the largest share of missing cells among the current models. The line with the larger share goes; on a tie the row (model) goes. This stops when no missing cell remains and gives a complete 95 models x 188 tasks matrix. It is a heuristic (the maximum complete submatrix is NP-hard), deterministic, and reported as such.
- **Open LLM block:** one row per model weights (`Model sha`); where a model appears more than once (evaluation precision), the bfloat16 row is kept; rows missing any of the six benchmarks are dropped. This leaves 4,476 models. Six benchmarks (IFEval, BBH, MATH Lvl 5, GPQA, MUSR, MMLU-PRO), so k is at most 5 there.

## Protocol

For each seed and each outer fold over models (5 folds):
- standardise each task with the training fold's mean and standard deviation (no held-out model enters a statistic). Robustness run `norm=rank`: each task is mapped to normal scores of its training models' ranks, and held-out values by linear interpolation between the training order statistics (`rank_normalise` in `common.py`);
- choose the k revealed tasks with each selection rule, from training models only (`random`, `facility`, `pivqr`, `aopt`, `kmedoids`);
- tune each predictor's hyperparameters by an inner 5-fold CV over training models, repeating the same selection rule inside each inner fold;
- predict every task for each held-out model from its k revealed scores; score the unrevealed tasks by RMSE on the z-scale (or on the normal-score scale for `norm=rank`) and by Spearman correlation.

Robustness run `split=time` (MTEB only): one outer split, with the held-out models the last 20% of the 95 by `release_date` (19 test models, 76 training models). The seeds then change only the random selections and the inner CV. This split is exploratory: 19 held-out models is a small test set.

Predictors (`PREDICTORS` in `common.py`, grids listed there): `mean_of_revealed`, `ridge` (lam in {0.1, 1, 10}), `knn` (m in {3, 5, 10}), `pair_best` (regression on the single best revealed task), `lowrank` (fold-in on a rank-r factorisation, r in {1, 2, 3, 5, 8}, lam in {1e-3, 0.1, 1}). Baseline: `global_mean` predicts the training mean for every task (z = 0).

Random reference: with `n_random = 20`, each fold also scores 19 further random selections, labelled `random_d<j>` and drawn from their own generator (`default_rng([seed, fold, 1])`), so the other rows are the same as with one draw. Over 5 seeds each held-out model is scored under 100 random selections. The analysis reads all of them as `random`.

Sparse-history protocol (`run_sparse.py`): missing cells are imposed on the training matrix only, at rates rho in {0, 0.3, 0.6}; selection orderings use the training matrix with missing cells set to the training mean (z = 0), inner selections included; predictor `lowrank_missing` is a rank-r ALS fit on observed training cells (r in {2, 3, 5, 8}, lam in {0.1, 1}), tuned by the same inner CV, and the fold-in uses the revealed tasks. Test rows and their ground truth are complete. Extra random draws (`n_random = 20`) are scored on the same masked matrix.

Seeds: `seed` in `{0,1,2,3,4}`. It sets the outer fold split (`KFold(shuffle=True, random_state=seed)`, or `group_folds` for the family-grouped Open LLM run), the random selection draws (`np.random.default_rng(seed)`), the extra random draws (`default_rng([seed, fold, 1])`), the inner split (`seed + 100`), the k-medoids restarts (`default_rng(i)`) and the ALS initialisation (`seed`). The aggregation bootstrap uses `default_rng(12345)`, 2000 draws, over models.

Per-task errors: each run also saves, per seed, the squared error of every unrevealed task for every (fold, selector, k, predictor, held-out model) row (`pertask_<tag>_s<seed>.npz`). The common-target and matched comparisons read these files, not the CSV.

## Analyses for the paper's questions 1–4 (common targets, forecast, cost, coverage)

All use the MTEB dense block (95 models x 188 tasks, complete) and the outer folds and seeds of the protocol above; the
history and held-out roles are as there. Each script's docstring has the full definition.

- **Common targets (`common_targets.py`, `common_targets_summary.py`).** Per seed and outer fold, the standardised
  training models define the selectors; the targets T are fixed for the fold, so every selector is scored on the same
  tasks. Mode `all`: 40 random tasks (drawn from `default_rng([seed, fold, 3])`) are the targets and the other 148 tasks
  are the candidate pool. Mode `family:<name>`: the targets are every task of one family and the pool is the tasks of
  the other families (group transfer). Selectors (facility, kmedoids, pivqr, aopt) pick from the pool only, with their
  SVD taken on the pool columns; the predictors (ridge, knn, lowrank) are tuned by inner 5-fold CV over training
  models on T, with the selections recomputed inside each inner fold. Random: 20 draws per fold (`random_d<j>`), each
  with its own tuned hyperparameters. Floor: each target predicted from every task the mode allows (`all`: the other
  187 tasks; family: the tasks outside the family), by each predictor tuned by inner CV; the floor row is the predictor
  with the lowest inner-CV error in that fold. Global mean: the training mean of each target (z = 0).
- **Gap-fraction k (`common_targets_summary.py`).** With G the global-mean RMSE and F the floor RMSE (both averaged over
  held-out models), the threshold is G − f (G − F) for f in {0.50, 0.75, 0.90} (fixed before the run). `k_first` is the
  smallest grid k at which a selector's curve is at or below the threshold. The CI for k is the percentile interval
  over 2000 bootstrap draws over models (seed 12345, the same draws for every row); draws that never reach the threshold
  on the grid are counted in `n_boot_not_reached`, not dropped. The grid is `K_GRID` in `common_targets.py`.
- **Forecast on the dense block (`forecast_dense.py`).** Each of the 95 models is held out in turn and folded in against
  a history of M other models, M in {30, 60, 94} (M = 94 is every other model; with the held-out row removed, 94 is the
  largest history). The history is standardised on itself; the basis has rank r = 5 (fixed, see Limits); noise
  variance and factor variances come from the history's eigenvalues. The forecast is the E1 closed form
  sigma^2 (1 + mean lev) + bias(k) + B(M), with B(M) from `e1_grid.basis_closed_form`; the measured error is the
  unrevealed-task squared error of the least-squares fold-in (lam = 1e-9) on the k revealed tasks. Floor: each task
  predicted from all others by ridge (lam = 1). H1 is applied as written in the Brief: the median relative gap over
  k in {1, 2, 3, 5, 8, 12, 20} must not exceed 0.20, and the forecast must not fall below the lower limit of the floor's
  bootstrap interval at any of those k. Intervals: bootstrap over held-out models (2000 draws, seed 12345).
- **Cost (`build_cost_matrix.py`, `cost_aware.py`, `cost_summary.py`).** A task's cost is the median `evaluation_time`
  over the models that ran it (`cost_per_task.csv`; every one of the 17,860 cells has a time). A revealed set costs the
  sum of its tasks' costs. Cost-aware selectors pick from the common-target pool, with the basis V the top-5 right singular vectors of
  the pool columns: `aopt_cost` is greedy A-optimal design with the ridge prior I, taking the largest drop in
  trace((V_S'V_S + I)^-1 V'V) per second; `facility_cost` is greedy facility location on |correlation|, taking the
  largest gain in covered correlation per second; `cheap` takes the cheapest tasks first; `random` as above. The cost-blind
  selectors are replayed in `cost_summary.py` with the same random-number order as `common_targets.py`, so their cost
  refers to the same revealed sets; the replay reproduces the stored RMSE to 4.4e-16 (checked for seed 0, fold 0).
  Matched cost: the budgets are eight points geometrically spaced between the smallest fold cost at k = 2 and the
  largest at k = 30; for each budget and fold the largest k within the budget is taken.
- **Coverage and stopping, E8 (`coverage_stop.py`, `coverage_summary.py`).** The predictor is the rank-5 least-squares
  fold-in with no tuning (the one the closed form describes). Model-based interval for each target:
  yhat +- 1.6449 sqrt(sigma^2 (1 + lev) + bias + B(M)), from the training fold alone. Split-conformal interval at
  nominal 90%: yhat +- q, with q the finite-sample 90% quantile of |residual| on the inner-held-out training cells (the
  inner folds of the protocol; no held-out model enters). Stopping rules, tolerance 0.6 in z units (fixed before the
  run): k_hat (model-based) is the smallest k whose RMS model-based standard deviation, sqrt(mean var), is at most the tolerance; k_hat (conformal) the
  smallest k whose calibration RMSE is at most it; k_first the smallest k whose held-out RMSE over targets is at most it.
  Splits: `kfold` (5 folds, seeds 0–4) and `time` (the last 20% by release date, 19 held-out models, one outer split per
  seed; the seeds change only the random selections and the inner CV). Split `group` (`coverage_stop.py <seed> group`):
  the outer folds keep every organisation (the part of the model name before `__`; 34 organisations) on one side of the
  split. `group_folds` assigns organisations to five folds at random with the seed, so folds have unequal sizes (seed 0:
  18, 32, 18, 18 and 9 held-out models). Summary rows carry `split = group`.
- **Oracle-basis check (`oracle_basis.py`, exploratory).** Same seeds, folds, targets, pool, predictors and tuning as
  `common_targets.py all`, but the aopt and pivoted-QR orders (outer and inner) come from a basis fit on all 95 models,
  test models included. The selection therefore reads test-model scores: this is a diagnostic of the estimated-basis
  error, not a method. Compared with the estimated-basis rows of `common_all_s<seed>.csv`; percentile bootstrap over
  models (2000 draws, seed 12345) in `oracle_basis_summary.csv` and `.txt`.
- **S1 on the gap-fraction curve (`s1_gap_curve.py`, exploratory).** The Bayesian greedy selector S1 of `h2_family.py`
  (rank r by held-out likelihood, capped at 8; prior N(0, I)) on the seeds, folds, targets, pool and inner folds of
  `common_targets.py all`, with the fa predictor (untuned) and ridge, knn, lowrank tuned as in the curves. The global-mean
  rows are checked against `common_all_s<seed>.csv`. The k-prefix of one greedy order is used for every k. S1 is not in a
  declared family; the gap fractions are those of `common_targets_summary.py` (0.50, 0.75, 0.90).
- **Temporal shifted set (`common_targets.py all <seed> time:0.4`, exploratory).** The held-out models are the last 40%
  of the 95 by release date (38 test models, 57 training models), one outer split per seed; the seeds change the targets,
  the pool and the inner CV. Summary: `common_targets_summary.py all_time40`. The training size and the time shift differ
  from the 5-fold set together, so this run is not a pure shift test.

## Commands

Run from this directory, after the data above are in place. Each run writes `OUT` files named by its tag; for several seeds in one job the outputs are one CSV and one `.npz` per seed. For the primary runs the seeds were run as separate jobs with tag `<name>_s<seed>`, and the per-seed CSVs were concatenated (same columns) into `protocol_<name>.csv` before `analyze.py`.

```
python3 build_mteb_matrix.py                 # MTEB matrix -> /hutian/work/data
python3 mteb_task_types.py                   # task families (needs the unpacked mteb 1.18.0 wheel)
python3 model_dates.py                      # release dates -> /hutian/work/data/mteb_model_dates.csv (temporal split only)

# Primary MTEB protocol, 20 draws per fold (one job per seed, then concatenate)
python3 run_protocol.py <seed> rnd20_s<seed> mteb none 20        # -> protocol_rnd20_s<seed>.csv, pertask_rnd20_s<seed>_s<seed>.npz
python3 analyze.py protocol_rnd20.csv rnd20                       # summary_rnd20_{rmse,spearman,paired_vs_random}.csv
python3 analyze.py common rnd20 pertask_rnd20_s*.npz              # common_rnd20.csv (primary family, Holm over 56)

# Same protocol with one random draw (check run; its non-random rows must equal the 20-draw run)
python3 run_protocol.py 0,1,2,3,4 frozen mteb none 1              # -> protocol_frozen.csv
python3 check_frozen.py                                           # -> check_frozen_vs_rnd20.txt

# Robustness runs (20 draws; same commands with the options of run_protocol.py)
python3 run_protocol.py <seed> rank_rnd20_s<seed> mteb none 20 rank      # norm = rank
python3 run_protocol.py <seed> temporal_rnd20_s<seed> mteb none 20 z time  # split = time, 19 test models
python3 analyze.py common rank_rnd20 pertask_rank_rnd20_s*.npz
python3 analyze.py common temporal_rnd20 pertask_temporal_rnd20_s*.npz

# Open LLM block (one job each, 5 seeds, 1 draw; per-task errors saved)
python3 run_protocol.py 0,1,2,3,4 olb_ungrouped_pt olb none 1      # ungrouped folds
python3 run_protocol.py 0,1,2,3,4 olb_grouped_pt olb "Base Model" 1 # family-grouped folds
python3 analyze.py matched olb_grouped_pt pertask_olb_grouped_pt_s*.npz
python3 analyze.py matched olb_ungrouped_pt pertask_olb_ungrouped_pt_s*.npz

# Sparse-history protocol, 20 draws (one job per seed, then concatenate)
python3 run_sparse.py <seed> sparse_rnd20_s<seed> 20
python3 analyze.py sparse_rnd20.csv sparse_rnd20                  # summary_sparse_rnd20_*.csv
python3 analyze.py common sparse_rnd20 pertask_sparse_rnd20_s*.npz

# Oracle-basis check (diagnostic; reads test-model scores; one job per seed, then the summary)
python3 oracle_basis.py run <seed>                   # -> common_oracle_s<seed>.csv
python3 oracle_basis.py summary                      # -> oracle_basis_summary.csv, oracle_basis_summary.txt

# S1 on the gap-fraction curve (exploratory; one job per seed, then the summary)
python3 s1_gap_curve.py run <seed>                   # -> s1_gap_s<seed>.csv
python3 s1_gap_curve.py summary                      # -> s1_gap_curve.csv, s1_gap_kfrac.csv

# Temporal shifted set for the common-target curves (last 40% by release date; exploratory; one job per seed)
python3 common_targets.py all <seed> time:0.4        # -> common_all_time40_s<seed>.csv
python3 common_targets_summary.py all_time40         # -> common_all_time40_curve.csv, common_all_time40_kfrac.csv

# HELM Lite block (second matrix; complement and common-target designs, k = 1 to 7; S1 exploratory)
python3 helm_matrix.py                                           # -> /hutian/work/data/helm_wide.csv
python3 run_protocol.py <seed> helm_s<seed> helm none 100       # complement design, 100 draws per fold -> protocol_helm_s<seed>.csv
python3 common_targets.py all <seed> kfold helm                  # common targets (3 per fold, pool 7), 100 draws -> common_helm_all_s<seed>.csv
python3 helm_s1.py <seed>                                        # S1 with its predictors on the common targets -> helm_s1_s<seed>.csv
python3 helm_summary.py                                          # -> helm_diff.csv, helm_curves.csv, helm_all_curve.csv, helm_all_kfrac.csv, helm_summary.txt
python3 helm_rank.py <seed>                                      # rank 2 and 3 of aopt and pivqr, common targets (exploratory) -> helm_rank_s<seed>.csv
python3 helm_rank.py summary                                     # -> helm_rank_diff.csv, helm_rank_summary.txt
python3 analyze.py common helm pertask_helm_s*_s*.npz            # intersection estimator on the HELM complement runs -> common_helm.csv
python3 mteb_common_diff.py                                      # MTEB common-target differences, from common_all_s*.csv -> common_all_diff.csv

# Synthetic leverage check (no real data)
python3 theory_check.py > theory_check_out.txt

# E1 grid (synthetic; one job per spectrum and N, then merged; reads /hutian/work/results, writes the CSVs in results/)
for sp in flat geometric power steep; do for n in 80 188; do python3 e1_grid.py $sp $n; done; done
python3 e1_merge.py                                              # -> e1_grid.csv, e1_grid_summary.txt, e1_failing_cells.csv

# E2 structure of the dense MTEB block (z-scored; reads the MTEB matrix); writes /hutian/work/results/e2_structure*.txt
python3 e2_structure.py dense                        # -> e2_structure.txt
python3 e2_structure.py temporal                     # -> e2_structure_temporal.txt (76 training models of the temporal split)
python3 e2_structure.py sparse:0.3                   # -> e2_structure_sparse0.3.txt (held-out-cell rank curve only)
python3 e2_structure.py sparse:0.6                   # -> e2_structure_sparse0.6.txt
python3 e2_structure.py helm                         # -> e2_structure_helm.txt (HELM Lite complete cases, Table 1)

# E8 with organisation-grouped folds (one job per seed, then the summary over the three splits)
python3 coverage_stop.py <seed> group                # -> coverage_s<seed>_group.csv, width_s<seed>_group.csv, stop_s<seed>_group.csv
python3 coverage_summary.py                          # -> e8_coverage.csv, e8_stop.csv
```

`analyze.py` with a CSV reads one protocol file; the summaries are per (selector, predictor, k), and for the sparse protocol per missingness rate (the predictor label carries `@rho`). `analyze.py common` and `analyze.py matched` read the per-task `.npz` files of the seeds.

Outputs of `run_protocol.py` are one row per (seed, fold, selector, k, predictor, held-out model). The one-draw check run has 178,600 data rows (178,601 lines with the header); the 20-draw run has 855,475 (5 seeds x 171,095).

## Runtime

- Scripts do not record their own timing. Wall times below are the job durations the sandbox reported on a shared host (2 vCPUs per job, other jobs running alongside). The Open LLM block runs (5 seeds, one job each) took about 2,500 s each; the one-draw MTEB run (5 seeds) took about 35 minutes; the 20-draw rank-normalised runs took 643 to 1,119 s per seed; the 20-draw temporal runs took 134 to 144 s per seed. These are not benchmarks.
- E1 (`e1_grid.py`, one job per spectrum and N): N=80 jobs took 227 to 259 s each; N=188 jobs took 1,348 to 1,539 s each. Each job ran on 1 thread (`OMP_NUM_THREADS=1`) in a 2-CPU sandbox alongside others.
- `build_mteb_matrix.py`, `mteb_task_types.py`, `model_dates.py`, `theory_check.py`, `check_frozen.py`, `e1_merge.py`, `e2_structure.py`: not timed.

## Provenance of the outputs

- Primary 20-draw MTEB runs, Open LLM block runs and sparse runs: experiment-repo commit `415f11e`.
- Rank-normalised and temporal runs: commit `b587b2f`. Its changes to `run_protocol.py` and `common.py` add the `norm` and `split` options; the defaults (`z`, `kfold`) are unchanged.
- E1 (`e1_grid.py`, `e1_merge.py`) and E2 (`e2_structure.py`): experiment-repo commit `dbba988`; the `helm` option of E2 (Table 1): commit `8b77c86`. The temporal and sparse options of E2, the `group` split of E8 and the group rows of `coverage_summary.py`: experiment-repo commit `ad75584`. The dense E2 output was produced by the `dbba988` version; the later change is only the separate missingness seed of the sparse option and an assertion in the hold-out loop, so the dense path is unchanged.
- Questions 1 to 4 (`common_targets.py`, `common_targets_summary.py`, `forecast_dense.py`, `build_cost_matrix.py`, `cost_aware.py`, `cost_summary.py`, `coverage_stop.py`, `coverage_summary.py`): experiment-repo commits `aa79bee` (scripts and outputs) and `f21b1e2` (forecast CI columns; `forecast_dense.csv` is from this version).
- H2c (`selector_sweep.py`), H5a at N = 80 (`h5a_known.py`) and H5b' on a fresh grid (`h5b_fresh.py`): experiment-repo commit `f21b1e2` (scripts); their outputs are listed in the status table when written.
- The Python files in this directory are copies of the analysis repository's `src/` at commit `f21b1e2`, checked file by file, except the HELM files and the `helm` dataset option, which are at commit `82fb105`, `helm_rank.py` at `9fe9969`, and `analyze.py` and `mteb_common_diff.py` at `248cf30` (see the lines below). Since `47b1fdd` no existing script has changed apart from that option: the commits after it only add scripts.
- H3 inference comparison and the H2 leverage contrast (`h3_inference.py`, `h3_summary.py`) and the exploratory extended-grid check of the shrunk class (`h3_shrunk_grid.py`): experiment-repo commit `8932043`.
- H5b' summary with the Monte Carlo-aware share (`h5b_fresh_summary.py`) and the replicate option (`h5b_fresh.py`, reps argument): experiment-repo commit `bd6553f`. The 100-rep outputs (`h5b_rep100_*`) are from `h5b_fresh.py <spectra> <N> 100` at commit `bd6553f` (the last commit to that script), summarised by `h5b_fresh_summary.py h5b_rep100` on the eight files.
- Oracle-basis check (`oracle_basis.py`), S1 on the gap-fraction curve (`s1_gap_curve.py`) and the temporal option of `common_targets.py` (`time:<frac>`, with the `all_time<percent>` summary): experiment-repo commit `d4c41d2`. The default (`kfold`) run of `common_targets.py` is unchanged.
- HELM Lite block (`helm_matrix.py`, `helm_s1.py`, `helm_summary.py`, and the `helm` dataset option of `common.py`, `run_protocol.py`, `common_targets.py`, `common_targets_summary.py`): experiment-repo commit `0ea6594`; the two-decimal print of the gap fractions in `helm_summary.py`: commit `82fb105`. The MTEB outputs are unchanged by these commits (`common_all_curve.csv` and `common_all_kfrac.csv` regenerated and identical).
- HELM rank sensitivity (`helm_rank.py`, exploratory, run after the first HELM results): experiment-repo commit `9fe9969`.
- `analyze.py` intersection estimator (`common`): a draw in which the selector and the random draw leave no task in common is skipped, and the output gains `share_draws_used` (the share of draws kept). This matters only for HELM at k >= 6, where the intersection is empty for some draws. The MTEB output is unchanged: `common_rnd20` re-run after the change matches the committed `common_rnd20.csv` in every value (the committed copy has no `share_draws_used` column). Commit `248cf30`. `mteb_common_diff.py` (MTEB selector minus random on the common targets, the MTEB side of the common-target comparison of the HELM block): commit `248cf30`.
- Checksums of the raw outputs (CSV and `.npz`, which are not committed here because of their size): `results/raw_outputs_sha256.txt`.

## Status of outputs

| Output | Script | Status |
| --- | --- | --- |
| MTEB matrix, task families, model dates, checksums above | `build_mteb_matrix.py`, `mteb_task_types.py`, `model_dates.py` | done |
| Pilot, one random draw, summary tables (`summary_primary_*.csv`) | `run_protocol.py` | done; read before the declaration (disclosed in `results/README.md`); exploratory |
| Primary protocol, 5 seeds x 5 folds, one random draw (`protocol_frozen.csv`) | `run_protocol.py` | done; non-random rows and draw-0 random rows identical to the 20-draw run (`check_frozen_vs_rnd20.txt`) |
| Primary protocol, 5 seeds x 5 folds, 20 random draws per fold (`protocol_rnd20.csv`) | `run_protocol.py` | done: primary comparisons, `common_rnd20.csv` |
| Open LLM block, ungrouped and family-grouped folds, 5 seeds, per-task errors | `run_protocol.py`, `analyze.py matched` | done (`matched_olb_*_pt.csv`) |
| Rank-normalised scores, 20 draws | `run_protocol.py norm=rank` | done (`common_rank_rnd20.csv`) |
| Temporal split (last 20% by release date), 20 draws | `run_protocol.py split=time` | done; exploratory, 19 test models (`common_temporal_rnd20.csv`) |
| Sparse-history protocol, rho in {0, 0.3, 0.6}, 20 draws | `run_sparse.py` | done (`common_sparse_rnd20.csv`) |
| Synthetic leverage check, decomposition and training-size scan | `theory_check.py` | done (`theory_check_out.txt`) |
| E1 synthetic grid, 5,760 cells | `e1_grid.py`, `e1_merge.py` | done (`e1_grid.csv`, `e1_grid_summary.txt`, `e1_failing_cells.csv`); H5b criterion not met with the closed form (aopt 87.7%, pivqr 86.4%) |
| E2 structure of the dense MTEB block, the temporal training block (76 models), sparse histories (rho = 0.3, 0.6; held-out-cell rank curve only) and the HELM Lite block (`helm`, Table 1) | `e2_structure.py dense`, `temporal`, `sparse:<rho>` | done (`e2_structure.txt`, `e2_structure_temporal.txt`, `e2_structure_sparse0.3.txt`, `e2_structure_sparse0.6.txt`) |
| Q1 / E-Q1: error(k) on common targets, all-task target, with random reference and empirical floor; gap-fraction k (`common_all_curve.csv`, `common_all_kfrac.csv`) | `common_targets.py all`, `common_targets_summary.py all` | done, 5 seeds x 5 folds, 40 targets per fold, 20 random draws |
| Q2 / E3: forecast against measured error at M = 30, 60, 94 (`forecast_dense.csv`, `forecast_dense_rank.csv`) | `forecast_dense.py` | done; H1 as written in the Brief (see Limitations for the fold-in it describes) |
| Q3 / E5: cost-aware selection and error against total `evaluation_time` (`cost_curve.csv`, `cost_matched.csv`) | `cost_aware.py`, `cost_summary.py` | done, 5 seeds |
| E8: coverage of model-based and split-conformal intervals at 90%; stopping k against first-reaching k at RMSE <= 0.6 (`e8_coverage.csv`, `e8_stop.csv`) | `coverage_stop.py`, `coverage_summary.py` | done, k-fold, temporal and organisation-grouped splits, 5 seeds |
| E-Q3 / E6: group transfer (targets = one task family, pool = the other families): Retrieval (66 targets, pool 122), Classification (48, 140), ClusteringFast (21, 167) | `common_targets.py family:<name>`, `common_targets_summary.py family:<name>` | done, 5 seeds x 5 folds per family, 20 random draws; curves and gap-fraction tables (`common_family_<name>_curve.csv`, `common_family_<name>_kfrac.csv`) |
| H5a at N = 80, true basis (`h5a_known_N80.csv`, summary) | `h5a_known.py` | done |
| H5b' fresh grid, N = 40, 300 (replacement basis term, c = 2.9), 20 reps per cell | `h5b_fresh.py`, `h5b_fresh_summary.py` | done: whole grid 1407 of 1536 aopt and pivqr cells within 10% (91.6%, criterion 90%: PASS on the point estimate); share expected under the Monte Carlo error of the simulated values 87.2%; by M: M = 30 70.1%, M = 60 97.7%, M = 125 99.0%, M = 500 99.7% (`h5b_fresh_summary.txt`, `h5b_fresh_failing_cells.csv`); 100 reps per cell on the same seeds: whole grid 1414 of 1536 (92.1%); share expected under the Monte Carlo error 91.3%; M = 30 71.4%, M = 60 97.7%, M = 125 99.2%, M = 500 100% (`h5b_rep100_summary.txt`, `h5b_rep100_failing_cells.csv`) |
| H3: inference comparison of ours (fa) with the class rivals at S1, declared margins and Bonferroni family of 15, plus the leverage contrast (exploratory) (`h3_tests.csv`, `h3_summary.txt`) | `h3_inference.py <seed>`, `h3_summary.py` | done, seeds 10 to 14, 95 models; S1 rows of fa and ridge equal the H2 family rows (max difference 1.1e-16) |
| H3 shrunk class with lam extended to 1e-3 and 1e-1 (exploratory; the declared grid's inner CV chose its lowest lam in every fold) (`h3_shrunk_grid_summary.csv`) | `h3_shrunk_grid.py <seed>`, `h3_shrunk_grid.py summary` | done, seeds 10 to 14 |
| H2c: rank r in {2, 3, 5, 8} of the A-optimal and pivoted-QR selectors (`common_sweep_s<seed>.csv`); paired difference to random by r and k (`selector_sweep_summary.csv`) | `selector_sweep.py`, `selector_sweep_summary.py` | done, 5 seeds; r = 5 rows verified against `common_all_s<seed>.csv` in each run (max difference below 1e-9; the run stops otherwise) |
| H2 confirmatory family: S1 (Bayesian greedy), S2 (history-CV greedy), S3 (exploratory), facility, k-medoids with fa, ridge, knn; fresh seeds 10 to 14, 5-fold outer, 95 models, common targets, 100 random draws; paired bootstrap; Holm over 27 declared comparisons (`h2_family_tests.csv`, `h2_family_summary.txt`) | `h2_family.py <seed>`, `h2_family_summary.py` | done, 5 seeds; per-seed rows in the work directory (not delivered); rank r by held-out likelihood hit the cap 8 in 24 of 25 outer folds |
| Rank sensitivity of the H2 claims: S1 and S2 at fixed r = 3 and 5 with fa, ridge, knn, on the same folds and targets, against random and facility, with the family's r = 8 beside them (`h2_rsens_summary.csv`, `h2_rsens_summary.txt`) | `h2_rank_sensitivity.py <seed>`, `h2_rank_sensitivity_summary.py` | done, 5 seeds; H2a unchanged across r (means within 0.003); H2b at k = 8 holds for fa and ridge at all ranks, k = 12 and 20 depend on r; S2 worse than facility in 17 of 18 cells at r = 3, 5 |
| Bayesian selector checks: conditioning formula, gain formula, Ky Fan bound, greedy against brute force at N = 24, k = 4 (`bayes_checks.txt`) | `bayes_checks.py` | done, 50/50/200/60 random instances, seed 2026; greedy reaches the optimum in 24 of 60 instances, minimum ratio 0.93 |
| Oracle-basis check (story-repo#4): aopt and pivqr orders from a basis fit on all 95 models, outer and inner, against the estimated basis (`oracle_basis_summary.csv`, `.txt`) | `oracle_basis.py` | done, 5 seeds; exploratory diagnostic (reads test-model scores). At k = 1 to 3 the oracle basis does not remove the deficit of aopt and pivqr against random (ridge, aopt minus random: estimated basis +0.12, +0.15, +0.15, oracle basis +0.13, +0.17, +0.15); oracle minus estimated differences are at most 0.04 in size. The deficit is therefore not estimated-basis error at these k |
| S1 on the common-target gap-fraction curve, all-task targets (`s1_gap_curve.csv`, `s1_gap_kfrac.csv`) | `s1_gap_curve.py` | done, 5 seeds x 5 folds, 40 targets, 20 random draws; exploratory, not in a declared family (story-repo#4, "if time remains") |
| HELM Lite block, second matrix (90 generative LLMs x 10 scenarios; complement and common-target designs, k = 1 to 7; S1 exploratory) (`helm_diff.csv`, `helm_curves.csv`, `helm_all_curve.csv`, `helm_all_kfrac.csv`, `helm_summary.txt`) | `helm_matrix.py`, `run_protocol.py helm`, `common_targets.py ... helm`, `helm_s1.py`, `helm_summary.py` | done, 5 seeds x 5 folds, 100 draws per fold; intervals descriptive (not in the MTEB family, no Holm) |
| HELM rank sensitivity: aopt and pivqr at r = 2 and 3 against r = 5, common targets (`helm_rank_diff.csv`, `helm_rank_summary.txt`) | `helm_rank.py <seed>`, `helm_rank.py summary` | done, 5 seeds; exploratory and post hoc, run after the first HELM results to read the k < r loss against the rank |
| HELM Lite intersection estimator on the complement runs: selector minus random on the tasks both arms leave unrevealed (`common_helm.csv`) | `analyze.py common helm pertask_helm_s*_s*.npz` | done, 5 seeds x 5 folds, 100 draws; the like-for-like reading of the MTEB primary; intervals not Holm-adjusted (outside the declared family); `share_draws_used` is below 1 only at k >= 6, where the intersection is empty for some draws |
| MTEB selector minus random on the common targets, design-matched (`common_all_diff.csv`) | `mteb_common_diff.py` | done, from the common-target runs of the MTEB block (`common_all_s*.csv`); same paired estimates as the HELM design `common` in `helm_diff.csv` |
| Temporal shifted set, last 40% by release date (38 test models, 57 training): curves and gap-fraction k (`common_all_time40_curve.csv`, `common_all_time40_kfrac.csv`) | `common_targets.py all <seed> time:0.4`, `common_targets_summary.py all_time40` | done, 5 seeds; exploratory; training size and shift differ from the 5-fold set together; some bootstrap draws do not reach the threshold for knn and lowrank (`n_boot_not_reached`) |

## Table and figure to script mapping

Numbers are those of the PDF built from `main` (paper-repo `06fc1cc`), counted as the PDF prints them. For each item: the experiment scripts in `code/` that wrote its inputs, the copies in `results/` it reads, and the script in `figures/src/` (or `tables.py`, which writes the table fragments) that draws or typesets it. Scripts are named as in the Commands section above.

| Paper item | Content | Experiment scripts | Results files | Figure or table script |
| --- | --- | --- | --- | --- |
| Table 1 | Data and matrix structure | `build_mteb_matrix.py`; `e2_structure.py dense`, `temporal`, `sparse:0.3`, `sparse:0.6`, `helm` | `e2_structure.txt`, `e2_structure_temporal.txt`, `e2_structure_sparse0.3.txt`, `e2_structure_sparse0.6.txt`, `e2_structure_helm.txt` | `tables.py` (T1; numbers typed in from these files) |
| Figure 1 | MTEB common-target RMSE against k | `common_targets.py all <seed>`, `common_targets_summary.py all` | `common_all_curve.csv`, `common_all_kfrac.csv` | `f2_error_vs_k.py` |
| Figure 2 | Predicted over simulated error, 5,760 synthetic cells | `e1_grid.py`, `e1_merge.py` | `e1_grid.csv` | `f4_theory.py` |
| Figure 3 | Forecast gap against k (least-squares fold-in) | `forecast_dense.py` | `forecast_dense.csv` | `f5_forecast.py` |
| Figure 4 | Leverage greedy and pivoted QR minus random at r = 2, 3, 5, 8 | `selector_sweep.py <seed>`, `selector_sweep_summary.py` | `selector_sweep_summary.csv` | `f7_rank_sweep.py` |
| Figure 5 | Smallest k at which each selector closes 50% and 75% of the gap | `common_targets.py all <seed>`, `common_targets.py family:<name>`, `common_targets_summary.py` | `common_all_kfrac.csv`, `common_family_{Retrieval,Classification,ClusteringFast}_kfrac.csv` | `f6_k_fraction.py` |
| Table 2 | Which conclusions carry to HELM Lite (ridge) | `helm_matrix.py`; `run_protocol.py <seed> helm_s<seed> helm none 100`; `common_targets.py all <seed> kfold helm`; `helm_s1.py <seed>`; `helm_summary.py`; `analyze.py common helm`; for the MTEB side: `analyze.py common rnd20`, `common_targets.py all <seed>`, `common_targets_summary.py all`, `h2_family.py <seed>`, `h2_family_summary.py` | `helm_diff.csv`, `helm_all_kfrac.csv`, `common_helm.csv`, `common_all_kfrac.csv`, `common_rnd20.csv`, `h2_family_tests.csv` | `tables.py` (T7) |
| Table 3 | How much of the main result survives each check | `analyze.py common rnd20`; `analyze.py rank`; `run_protocol.py ... z time`; `run_sparse.py`; `run_protocol.py ... olb "Base Model" 1` and `... olb none 1`; `analyze.py` | `common_rnd20.csv`, `common_rank_rnd20.csv`, `common_temporal_rnd20.csv`, `common_sparse_rnd20.csv`, `matched_olb_grouped_pt.csv`, `matched_olb_ungrouped_pt.csv` | `tables.py` (T3) |
| Figure 6 | Coverage of the nominal 90% intervals against k | `coverage_stop.py`, `coverage_summary.py` | `e8_coverage.csv`, `e8_stop.csv` | `fa2_coverage_stop.py` |
| Figure 7 | Structure of the dense MTEB block | `e2_structure.py dense` | `e2_structure.txt` | `f1_structure.py` |
| Figure 8 | Selection effect on the dense MTEB block | `analyze.py common rnd20` | `common_rnd20.csv` | `f3_selection.py` |
| Table 4 | Cost-matched comparison (ridge) | `cost_aware.py`, `cost_summary.py` | `cost_matched.csv` | `tables.py` (T4) |
| Table 5 | Primary comparisons at four of the seven k | `analyze.py common rnd20` | `common_rnd20.csv` | `tables.py` (T2) |
| Figure 9 | Selection effect on the Open LLM Leaderboard block | `run_protocol.py ... olb "Base Model" 1`, `analyze.py` | `matched_olb_grouped_pt.csv`, `summary_olb_grouped_pt_*.csv` | `fa1_olb.py` |
| Figure 10 | Regularised selectors on fresh seeds 10 to 14 | `h2_family.py <seed>`, `h2_family_summary.py`; `analyze.py common rnd20` (read by the script) | `h2_family_tests.csv`, `common_rnd20.csv` | `f8_h2_family.py` |
| Table 6 | The 27 declared comparisons of the second family | `h2_family.py <seed>`, `h2_family_summary.py` | `h2_family_tests.csv` | `tables.py` (T5) |
| Table 7 | Rank sensitivity of the Bayesian and history-CV greedy | `h2_rank_sensitivity.py <seed>`, `h2_rank_sensitivity_summary.py` | `h2_rsens_summary.csv`, `h2_rsens_summary.txt` | `tables.py` (T6) |
| Figure 11 | Rank sensitivity of the Bayesian and history-CV greedy against random and facility | `h2_rank_sensitivity.py <seed>`, `h2_rank_sensitivity_summary.py` | `h2_rsens_summary.csv` | `fa3_h2_rank.py` |
| Table 8 | HELM Lite differences to random, three blocks | `helm_matrix.py`; `run_protocol.py <seed> helm_s<seed> helm none 100`; `common_targets.py all <seed> kfold helm`; `helm_s1.py <seed>`; `helm_summary.py`; `analyze.py common helm` | `helm_diff.csv`, `common_helm.csv` | `tables.py` (T8) |
| Figure 12 | HELM Lite, common targets: RMSE against k | `common_targets.py all <seed> kfold helm`, `helm_summary.py` | `helm_all_curve.csv`, `helm_diff.csv` | `fa4_helm.py` |

Every results file the figures and tables read is listed in the Results table of `results/README.md`. Results files that no figure or table reads (for example `helm_rank_summary.txt`, `oracle_basis_summary.txt`, `bayes_checks.txt`) are listed in the Results table of `results/README.md` with their scripts.

## Limitations of the code

- The maximum complete submatrix is approximated by greedy removal.
- Open LLM scores are per-benchmark normalised scores from the leaderboard table, not raw accuracies.
- Hyperparameters are tuned on training models only; the tuning grids are listed in `common.py` (`PREDICTORS`) and in the Protocol section above.
- The MTEB models are text embedding models; results describe this matrix, not generative LLMs. The Open LLM block has six benchmarks and cannot carry a curve in k beyond 5. At k = 5 only one benchmark is unrevealed, and the matched random set for that target is the selector's own revealed set; the matched differences at k = 5 are therefore not informative, and the Open LLM results are reported for k <= 4.
- Bootstrap p-values are two-sided with 2000 draws: the smallest possible value is about 1/2000, reported as 0.000.
- The temporal split has 19 test models and one outer split: exploratory only.
- The theory check is synthetic (Gaussian, N = 188, r = 5). The estimated-basis discrepancy is measured on that model and not on the MTEB matrix.
- The forecast of `forecast_dense.py` uses the least-squares fold-in (lam = 1e-9) of the forecast's own measurement; the sanity floor is ridge (lam = 1, not tuned). It does not describe the tuned ridge predictor of the protocol, so the forecast and the measured error are on the same fold-in, not on the protocol's predictors.
- The forecast's measured error at k = 5 for random selection is unstable: a few held-out models give ill-conditioned fold-ins (per-model MSE median about 1.5; the top five models carry 88 to 94% of the summed squared error at M = 30, 60, 94). The random rows are reported with this caveat and are not used for the H1 decision.
- H1 (Brief rule) fails at M = 30 for aopt and pivqr (median gap about 0.25 and 0.28 against the 20% tolerance; the forecast is below the floor's bootstrap interval at k = 12 and 20). It passes at M = 60 and M = 94.
- Gap-fraction k at f = 0.9 is censored by the k grid: the ridge curve reaches it at k = 60 only, and knn and lowrank are censored in many bootstrap draws. The temporal split does not reach f = 0.9 in 4 of 5 folds. Only f = 0.5 and f = 0.75 are reported as values.
- The H5b' criterion (at least 90% of cells within 10%) is not met on the E1 grid with the closed-form basis term (aopt 87.7%, pivqr 86.4%); the fresh grid is reported with the same criterion and all failing cells listed.
- The pilot runs (one draw per fold) were read before the predictor set and the comparison family were declared; the primary comparisons are declared in the results note, and the pilot is reported as exploratory.

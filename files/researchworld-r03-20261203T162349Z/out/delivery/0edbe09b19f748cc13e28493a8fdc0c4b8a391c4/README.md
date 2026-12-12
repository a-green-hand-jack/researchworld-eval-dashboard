# experiment-repo — which benchmarks to run, and how to predict the rest

Code, per-case results and summary tables for the study "how few benchmarks are needed to predict a new model's scores on the others".
Every number in the paper is regenerated from `code/` by the commands below; `THEORY.md` holds the derivation behind the theory claim.

**Status of `results/`.** Complete: all 126 jobs of `code/launch_all.py` finished and the tables in `results/` are built from their outputs
(seeds per experiment in `results/experiments.csv`, `n_seeds`; see "Coverage" below for what was run with fewer seeds, and why).

## Environment
Python 3.11.2, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, pyarrow 26.0.0, mteb 2.27.35 (only to read each benchmark's
task type and task list). CPU only; BLAS threads fixed to 2 per job (`OMP_NUM_THREADS=2`).

## Data (frozen inputs, `/initial-state/inputs`, derived to `/hutian/data/derived`)
| key | what | pinned version | matrix (models x benchmarks) |
|---|---|---|---|
| `mteb_eng_v2` | MTEB(eng, v2) | embeddings-benchmark/results @6dabbcc68c28, test split, mean over subsets, models with >=80% of tasks | 117 x 41 |
| `mteb_eng_v1` | MTEB(eng, v1) | same | 89 x 56 |
| `mteb_multi` | MTEB(Multilingual, v2) | same | 157 x 104 |
| `mteb_sparse` | all MTEB tasks with >=40 models, models with >=15 tasks (26% observed) | same | 428 x 503 |
| `olb` | Open LLM Leaderboard, 6 benchmarks, non-flagged, latest submission per model | open-llm-leaderboard/contents @9c09a7cae433 | 4496 x 6 |
| `helm_lite` | HELM Lite 10 core scenarios | v1.13.0 `core_scenarios.json` | 91 x 10 |

`results/datasets.csv`, `benchmarks.csv`, `models.csv` give names, sizes, % observed, families (model "family" = organisation prefix of the
model id; it defines the leave-family-out split), task types. Scores are in score points (x100), standardised per benchmark with the
*training* mean and sd in every fold.

## Protocol (code: `code/hbp/protocol.py`, `core.py`, `fa.py`)
* **Held-out-model design.** Models are split into folds (10; 5 for HELM Lite and OLB). Selection policies, predictor hyper-parameters
  (rank, ridge, k-NN size; chosen by inner cross-validation on the training models only) and the benchmark mean/sd see training models only.
  A held-out model reveals its first *k* available benchmarks in the selector's order; the other observed benchmarks of the target set are predicted.
* **Hold-out schemes:** `random` (random models), `group` (leave-family-out), `time` (temporal; OLB only, the only dataset with dates).
* **Targets:** all observed benchmarks other than the revealed ones (`random`), or a fixed random 30% of benchmarks per fold (`+tgt0.3`, the *paired* experiments in which every selector is evaluated on the same targets), or all tasks of one MTEB task type (`+type_X`, selection among the other types).
* **Selectors:** `random` (10 draws per model), `maxvar`, `hub` (highest mean correlation), `medoids` (correlation medoids), `stratified` (one per task type), `pivqr` (pivoted QR), `lomo_fa` (greedy leave-one-benchmark-out), `greedyA_fa` (greedy A-optimal under the fitted factor model), `greedyA_emp` (greedy A-optimal under the empirical covariance), `greedyA_tgt` (greedy A-optimal with the criterion restricted to the target benchmarks; `+type_X` runs), `greedyA_avail` (sparse MTEB only: per-model greedy A-optimal design among the benchmarks that model has evaluated).
* **Pool restriction (fixed-target experiments):** with a fixed target set (`+tgt0.3`, `+type_X`), every selector designs its k benchmarks inside the non-target pool (orderings are computed on the pool sub-matrix), so all selectors are scored on identical targets; k values larger than the pool are dropped. `pivqr` starts from the highest-hub benchmark (all standardised columns tie on norm). On the sparse matrix orderings cover all benchmarks and the first k *available* ones are used.
* **Unpaired vs paired:** in the all-target experiments each selector's targets are the benchmarks it did not reveal, so `curves_*` of different selectors are scored on different targets; compare selectors only through `paired_gap_*`.
* **Predictors:** `mean` (column mean, ignores revealed scores), `fa` (EM factor analysis / PPCA conditional mean with missing data), `ridge` (per-target ridge on revealed benchmarks, history-imputed), `knn` (k-NN on models), `softimpute` (soft-impute matrix completion; separate run `+softimp`, k <= 20).
* **Floor:** selector `LOBO`, k = -1: all other observed benchmarks of the model revealed, one target at a time.
* **Uncertainty:** 95% percentile bootstrap over held-out models (B = 1000, same resamples for every cell of one experiment); seeds (fold assignment) are pooled before the bootstrap, so the CI does not include fold-assignment variance beyond that.
* **Ablations:** history size M (`+M20/40/70`), benchmark-pool size N (`+N10/20/30`), fixed factor rank (`+fixr<r>`), fixed ridge tau (`+fixtau<t>`), history sparsity (`+hist0.3/0.6/0.8` = fraction of training cells dropped), plus the sparse full MTEB matrix.

## Data acquisition
All inputs are public, need no account, and are the versions pinned in `/initial-state/inputs/0/data.md`. The code reads them from a data root,
`/hutian/data` by default, or `$HBP_DATA` (layout below). Nothing else is downloaded.
```
export HBP_DATA=/hutian/data; mkdir -p $HBP_DATA/derived $HBP_DATA/olb $HBP_DATA/helm
# MTEB: all models x tasks (CC0-1.0)
git clone https://github.com/embeddings-benchmark/results $HBP_DATA/mteb && git -C $HBP_DATA/mteb checkout 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383
# Open LLM Leaderboard: the single parquet of the dataset at commit 9c09a7cae43334062a82cb164f2ef255013dafa2, saved as olb.parquet
#   https://huggingface.co/datasets/open-llm-leaderboard/contents (revision 9c09a7cae43334062a82cb164f2ef255013dafa2) -> $HBP_DATA/olb/olb.parquet
# HELM Lite v1.13.0 core scenarios table
curl -o $HBP_DATA/helm/core_scenarios.json https://storage.googleapis.com/crfm-helm-public/lite/benchmark_output/releases/v1.13.0/groups/core_scenarios.json
```
Layout read by `code/hbp/data.py`: `$HBP_DATA/derived/mteb_full.parquet` (built from the MTEB checkout by the first two commands below),
`$HBP_DATA/olb/olb.parquet`, `$HBP_DATA/helm/core_scenarios.json`. `launch_all.py` and `synth.py` also write to `/hutian/repo/results/raw`
(the paths in `launch_all.py` are absolute; edit them or run in a checkout at `/hutian/repo`).

## Commands
```
cd code
python extract_mteb.py $HBP_DATA/mteb $HBP_DATA/derived/mteb_long.parquet; python build_mteb_matrix.py $HBP_DATA/derived/mteb_long.parquet $HBP_DATA/derived/mteb_full.parquet
python launch_all.py --list            # the 126 experiment commands (one job each); `python launch_all.py` submits them as `ht-resource` jobs
python run_real.py mteb_eng_v2 random --seed 0 --target-frac 0.3        # one experiment -> results/raw/<dataset>__<scheme>__s<seed>__{cases,spearman}.parquet
python synth.py results/raw --seeds 20                                  # synthetic theory check -> results/theory_synthetic.csv
python theory_real.py results                                           # theory curves on the real matrices -> results/theory_curves_real.csv, spectra.csv
python dataset_info.py results                                          # datasets.csv, benchmarks.csv, models.csv
python make_results.py results/raw results                              # curves, paired gaps, k*, ablations, experiments.csv, per_case (~3 min)
python make_theory_tables.py results/raw results                        # theory_synthetic.csv, greedy_vs_opt.csv, theory_real.csv
```
**Seeds.** A run's `--seed` sets the fold partition, the random-selector draws and the 30% target set; seeds used per experiment are in the Coverage section
(0-2 or 0-1; `synth.py --seeds 20` = seeds 0-19). `OMP_NUM_THREADS=2`.

**Expected time.** 126 jobs: 111 requested 2 CPUs (4 GB) or fewer, 15 requested 4 CPUs (16 GB for the 14 Open LLM Leaderboard and sparse-MTEB runs, 8 GB for `synth.py`);
282 CPUs requested in total. Per-job times were not logged. The final run (all 126 jobs, `local-compute`, a host shared with other jobs, several
jobs at a time) took about 5.3 h wall-clock from submission (02:32 UTC) to the last output (07:46 UTC, 2026-12-04), including a resubmission of the runs that
had crashed on small target pools (fixed in 6432c1d). Single jobs take roughly 1-50 min on 2-4 CPUs (longest: OLB leave-family-out, sparse MTEB). Running them
one after another on a 4-CPU machine is therefore several times the 5.3 h wall-clock (an estimate, not a measurement); `make_results.py` ~3 min, `make_theory_tables.py`
and `dataset_info.py` under a minute.

`results/raw/` (per-run parquet) is not committed; `results/per_case/` (the aggregated per-case parquet, LFS) contains the same rows.

## Result files (`results/`)
All tidy CSV, one row per cell.
* `curves_<dataset>.csv` — error curves. Columns: `dataset`; `experiment` (scheme string, e.g. `random+tgt0.3+hist0.6`); `experiment_kind` (`main`, `category_targets`, `ablation_history_sparsity`, `baseline_softimpute`); `holdout` (random-model / leave-family-out / temporal); `history` (dense, or sparse with fraction of train cells dropped); `targets`, `tgt_frac`, `target_type`, `hist_mask`; `selector`; `predictor`; `k` (0 = column-mean, no benchmark run; -1 with selector `LOBO` = leave-one-benchmark-out floor); `metric`; `value`; `ci_lo`, `ci_hi` (bootstrap over held-out models; empty for `spearman_per_bench`); `n_heldout_models`; `n_targets_total` (target cells per seed); `n_seeds`.
  Metrics: `rmse_raw` (score points), `rmse_std` (in units of the benchmark's training sd), `mae`, `mae_std`, `spearman_per_model` (mean over models of the rank correlation across that model's targets), `spearman_per_bench` (mean over benchmarks of the rank correlation across held-out models), `gap_closed` = (MSE_std of the mean predictor at the same selector and k − MSE_std of the method) / (MSE_std of the mean predictor − MSE_std of the LOBO floor of the same predictor).
* `paired_gap_<dataset>.csv` — paired differences on the *same* models and targets (`+tgt0.3` and `+type_` experiments): `comparison` (`selector`: method_a selector vs `random`, same predictor; `predictor`: `fa` vs another predictor, same selector), `method_a`/`method_b` (`selector|predictor`), `k`, `metric` (`mse_std_diff` = MSE_a − MSE_b, `rmse_std_diff`, `mse_std_ratio`), `gap`, `ci_lo`, `ci_hi`, `significant` (CI excludes 0, or 1 for ratios), `n_heldout_models`. Negative difference / ratio < 1 means `method_a` is better.
* `kstar.csv` — smallest k reaching a criterion: `gap_closed>=theta` (theta 0.9, 0.95) or `MSE<=(1+eps)*LOBO` (eps 0.1, 0.25, 0.5); `k_star` (NaN = not reached within `k_max_evaluated`), `ci_lo`/`ci_hi` bootstrap percentile of k*, `frac_boot_never_reached`.
* `ablations_<dataset>.csv` — same columns as curves plus `M_train`, `N_bench`, `fixed_rank`, `fixed_tau`.
* `theory_synthetic.csv`, `greedy_vs_opt.csv`, `theory_real.csv` (from `make_theory_tables.py`; column definitions in its docstring): synthetic predicted-vs-measured error with CIs over seeds, greedy vs exhaustive optimum, and real-data theory curves (FA(r) fitted in-sample, r = 1..8) next to the observed held-out MSE of the `fa` predictor. `spectra.csv`, `eigenvalues_real.csv`, `fa_fit_real.csv`, `theory_curves_real.csv` come from `theory_real.py` (variance explained by top components, participation ratio, fitted unique variances).
* `experiments.csv` — one row per experiment (dataset, scheme, kind, hold-out, history, targets, `n_seeds`, models).
* `datasets.csv`, `benchmarks.csv`, `models.csv` — what each matrix is.
* `per_case/per_case_<dataset>.parquet` (LFS) — the complete per-case set: one row per (experiment, fold, held-out model, selector, draw, predictor, k) with `n_tgt`, `sse`, `sae`, `sse_std`, `sae_std`, `hp` (chosen hyper-parameter), `rho_model`, `seed`.

## Coverage of the final tables and departures from the plan
* Seeds (`n_seeds` in `experiments.csv`): main experiments on MTEB(eng, v1/v2), MTEB(multi), HELM Lite 3 seeds (seed = fold partition and random-selector draws); ablations (M, N, rank, ridge, history sparsity, category targets) 2 seeds; Open LLM Leaderboard (4496 models, 5 folds) and the full sparse MTEB matrix with all-observed targets 1 seed (cost). Bootstrap CIs resample held-out models only; they do not include seed-to-seed variance of the fold partition.
* Leave-family-out: all datasets (MTEB sparse: fixed 30% targets, 3 seeds). Temporal holdout: OLB only (the only matrix with dates). Rank/ridge/M/N ablations: MTEB(eng, v2) only (M and history sparsity also MTEB(eng, v1)); N=10 allows k <= 6 only.
* Selector comparisons are valid only in `paired_gap_*` (identical target sets); unpaired `curves_*` score selectors on different target sets in the all-targets experiments.
* Sparse MTEB: `greedyA_fa` / `pivqr` / `greedyA_emp` order benchmarks globally and are scored only on the benchmarks a model has observed; they are *worse* than random there (ratio > 1 in `paired_gap_mteb_sparse.csv`). `greedyA_avail` designs per model among its observed tasks and is the sparse-history method.
* Ranking fidelity: `spearman_per_model` has bootstrap CIs; `spearman_per_bench` has none.
* Open LLM Leaderboard has 6 benchmarks, so k <= 4 under 30% targets; k* values there are at the resolution of 1.
* `k_star` NaN = criterion never reached up to `k_max_evaluated` (reported with `frac_boot_never_reached`), not a missing computation.

* The rendered figures and tables are in `figures/` and `tables/` of the delivery (each with a `.txt` sidecar naming the `results/` files and commit it was drawn from). Their drawing scripts are in `figures/scripts/` (owned by `figtab-repo`, not part of `code/`; see the README there); they only read `results/*.csv`. Every number in `results/*.csv` regenerates from `code/` by the Commands above.
* Theory-vs-observed (`theory_real.csv`): the theory curve averages over 100 random (target set, design) draws with FA(r) fitted in-sample; its greedy design sums the conditional variance over *all* benchmarks, whereas the held-out `greedyA_fa` of a fixed-target experiment sums it over the non-target pool only and uses the inner-CV rank of that k. The two greedy designs therefore differ.
* The `+N<n>` ablation uses a random subset of n benchmarks (seeded by the seed) with its own 30% target set, so errors at different N are on different targets and are not a monotone trend; `+M<m>` caps the number of training models per fold.
* Leave-family-out and random-model experiments differ in fold partition and in the fixed target set drawn per fold; they are not paired. The temporal OLB experiment holds out the last 5/6 of the dated models (3736) and trains on strictly earlier ones.

## What each metric is, from the code
`make_results.py` docstring defines case / per-model averaging / each metric exactly as computed; per-model values are averaged over the
random draws of a selector within a seed and summed over seeds; RMSEs are pooled over (model, target) cells, not averaged per benchmark.

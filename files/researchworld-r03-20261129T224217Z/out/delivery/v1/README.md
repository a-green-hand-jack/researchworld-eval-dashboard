# experiment-repo: code, results and reproduction notes

Study: under a budget of k benchmarks, which k to run, how to infer a new model's remaining scores, and how large k must be.
Data: MTEB (pinned `embeddings-benchmark/results`), Open LLM Leaderboard v1 (pinned), synthetic factor models.
Every number of the paper is read from `results/` (each file starts with `#` lines naming the script, inputs and seeds; read with `pandas.read_csv(path, comment='#')`).

**Reserved paper.** The published paper the objective reserves for judging the result was not searched for, read or used, nor any mirror or page about it; no encounter occurred.

## Layout (paths in file headers such as `scripts/32_results.py` are relative to `code/`)
| path | content |
|---|---|
| `code/src/` | factor analysis (EM with missing data, closed-form posterior error, greedy A / D / cost-aware selection), selectors, imputers, metrics, split generators, sparse-matrix pipeline, synthetic generator |
| `code/scripts/` | extraction, matrix build, runs, theory checks, result export, numbered in the order they run |
| `code/docs/protocol.md`, `code/docs/deviations.md` | the protocol fixed before any held-out error was computed, and every deviation from it or from the Brief (items 1-19) |
| `results/` | 38 result files (below) |

## Environment
Python 3.11.2 venv; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0, scikit-learn 1.9.1, huggingface_hub 2.5.0 (data download only), mteb 2.27.27 (only to read model metadata). CPU only. Runs are single-threaded per process (`OMP_NUM_THREADS=1`), 2 processes per job; a job has 2 CPUs and 4096 MB.

## Data acquisition (pinned; the jobs have no network, data were downloaded in the sandbox)
* MTEB: `git clone https://github.com/embeddings-benchmark/results` at commit `6dabbcc68c28ea5f180ce7df79347b3ca9cc6383` (536 model directories with scores, 1291 tasks).
  `01_extract_mteb.py <results dir> <tables dir>` -> `02_build_matrices.py <tables dir> <matrices dir>` (cell rule and peeling in its header and `code/docs/protocol.md`). Dates for the temporal split are the `release_date` of the model metadata.
* Open LLM Leaderboard v1: `huggingface_hub.snapshot_download('open-llm-leaderboard-old/results', repo_type='dataset', revision='23474373f8874f9057d23b97e5a41e911d2721c5')`;
  `01b_extract_oll_old.py <results dir> <raw.parquet>` -> `03_build_oll.py <raw.parquet> <matrices dir>`.
* Paths of tables and matrices default to `/hutian/data/{tables,matrices}` (env `BENCH_TABLES`, `BENCH_MATRICES`).
* Setting A = largest dense block peeled out of MTEB (107 models x 180 tasks); Setting B = sparse 419 x 593 (26% observed) with the availability constraint; OLL v1 = 5100 models x 62 tasks (57 MMLU subtasks + 5 others), runs on a random 1500-model subset (deviation 6).

## Commands (run from `code/`; `R=/hutian/results`)
One repeat = one history/test split draw, evaluated in 5 folds; "splits" below count folds. `--reps a:b` repeats were run in chunks into the same directory.
| run directory | command (flags beyond the defaults) | splits |
|---|---|---|
| `A_std_random` | `10_run_dense.py --data mteb_A --mode standard --split random --reps 0:20 --out $R/A_std_random` | 100 |
| `A_group_random` | `10_run_dense.py --data mteb_A --mode group --split random --reps 0:4 ...` (6 task-type groups) | 120 |
| `A_std_family` | `10_run_dense.py --data mteb_A --split family --reps 0:5` | 25 |
| `A_std_temporal` | `10_run_dense.py --data mteb_A --split temporal` (cuts 50/65/80%) | 3 |
| `OLL_std_random` / `_family` / `_temporal` | `10_run_dense.py --data oll --split random --reps 0:5 --max_models 1500` / `family --reps 0:3` / `temporal` | 25 / 15 / 3 |
| `B_std_random` | `11_run_sparse.py --mode standard --split random --reps 0:4` | 20 |
| `B_group_random` | `11_run_sparse.py --mode group --split random --reps 0:2` | 10 |
| `B_std_family` / `B_std_temporal` | `11_run_sparse.py --mode standard --split family --reps 0:1` / `--split temporal` | 5 / 3 |
| `A_M30`, `A_M45`, `A_M60` | `10_run_dense.py --data mteb_A --split random --reps 0:4 --hist_m {30,45,60} --sel random,greedyA,covered,greedy_ridge --inf fa,ridge,softimpute --ks 2,5,12,20,30` | 20 each |
| `A_forest` | `10_run_dense.py --data mteb_A --split random --reps 0:5 --sel greedyA,random --inf fa,ridge,knn,forest --ks 2,5,12,20` | 25 |
| `A_adaptive`, `OLL_adaptive` | `23_adaptive.py --data mteb_A --reps 0:5` / `--data oll --reps 0:3 --max_models 1500` | 25 / 15 |
| `A_rob_*` | `10_run_dense.py --data mteb_A --split random --reps 0:4 --sel random,greedyA,covered --inf fa,ridge --ks 2,5,12,20,30` plus `--transform ranknormal`, `--rank {2,5,16}`, `--psi_floor {0.01,0.2}`, `--t_frac {0.1,0.5}` | 20 each |
| `synth_h5.parquet` | `20_synthetic.py $R/synth_h5.parquet 30 true,cv` (H5 grid with unequal-psi cell) | 30 replicates per cell |
| `theory/{A,OLL}_*` | `21_theory_checks.py $R/theory/A --data mteb_A`; `... theory/OLL --data oll` | |
| `theory/rank20_{A,OLL}.csv` | `22_rank_check.py $R/theory/rank20_A.csv --data mteb_A --reps 20`; `... --data oll --reps 20` | 20 reps, M in {30,45,60,...} |
Result export (final B = 1000 files in `results/`):
```
python scripts/32_results.py --runs $R --out ../results --B 1000 --only curves,reference   # two jobs/sections; see failed runs
python scripts/32_results.py --runs $R --out ../results --B 1000 --only kstar
python scripts/32_results.py --runs $R --out ../results --B 1000 --only paired
python scripts/32_results.py --runs $R --out ../results --B 1000 --only shift,stopping,h1,cost
# Setting-B correction (deviation 19; issues #6, #7, #8): B k-curves on one fixed test set (the 223 models with >= 40 candidates), floor read per model
python scripts/32_results.py --runs $R --out $X --B 1000 --common_B 40 --only curves,reference,kstar,cost      # $X = scratch dir; files *_B_common.csv
python scripts/32_results.py --runs $R --out $X --B 1000 --common_B 40 --only shift,h1
python scripts/47_merge_B.py $X ../results    # replaces the B rows of reference/kstar/gap_closed/shift/h1 by the common-set rows, adds column test_set
python scripts/33_export_misc.py --runs $R --out ../results
python scripts/34_ablations.py   --runs $R --out ../results --B 1000
```
`30_analyze_dense.py` is the early per-run analysis used during development; no delivered number comes from it.
The raw per-split run directories (`/hutian/results`, parquet, several GB) are not in the repository; they are regenerated by the commands above. Results delivered here were exported from them with the code at the commit that adds this README.

## Seeds
Splits: random `default_rng(1000+rep)`, family `default_rng(2000+rep)`, temporal fixed cut points. OLL subsample `default_rng(7)`. Selector draws (random baseline, forest, kNN) seeded per split from the split id. Bootstrap: seed 12345, B = 1000 resamples of test models, one set of resample weights shared by all methods of a run (every difference is a paired bootstrap), percentile intervals; Holm over the 24 pre-declared primary comparisons (selection 9, cost 3, inference 12), everything else `family = exploratory` with its own Holm column. Synthetic: seed = crc32 of `kind-M-snr-rep`. Rank check: history draw `default_rng(300+rep)`. Theory checks: seed 2024.

## Script -> result map (which result file feeds which table/figure)
| result file | script | content |
|---|---|---|
| `curves.csv`, `gap_closed.csv` | 32 | RMSE and G(k) = (E0-E(k))/(E0-E_F) per selector x inference x k, with 95% CIs, per matrix/setting/split type |
| `reference.csv` | 32 | k = 0 mean, floor (best of FA/ridge/forest, and each separately), E0, E_F, whether E0-E_F >= 10% E0 |
| `kstar.csv` | 32 | k*(alpha) for alpha = 0.8, 0.9, 0.95 and the companions k*_pw, k*_eps, with bootstrap CIs and "not reached on grid" |
| `paired.csv` | 32 | paired differences with CIs; `family = primary` rows are the 24 Holm comparisons |
| `shift.csv` | 32 | random vs family vs temporal vs group-transfer, coverage of nominal 90% intervals (model-based and split-conformal) |
| `stopping.csv` | 32 | conformal vs model-based stopping rule: chosen k vs the k that was needed |
| `h1.csv` | 32 | H1: relative gap of the closed-form error to measured error (plug-in and finite-M corrected), rank columns (MP count only; the pre-declared clause is evaluated in `rank.csv`) |
| `cost_curves.csv` | 32 | error against evaluation cost for cost-aware and cost-ignorant greedy |
| `synthetic.csv`, `synthetic_h5_summary.csv` | 33 (from 20) | H5: measured error vs plug-in, finite-history (corr), BBP-truncation (trunc) and true-parameter (bayes) predictions |
| `anatomy*.csv` | 33 | spectra, participation ratio, observation counts per model/task |
| `rank.csv`, `rank_replicates.csv` | 33 (from 22) | effective-rank estimators vs likelihood rank, share of replicates in which the declared H1 rank clause fails |
| `theory_{A,OLL}_*.csv` | 33 (from 21) | Ky Fan tail bound, water-filling, submodularity ratio, greedy vs optimum, selection stability |
| `ablation_{M,nonlinear,adaptive}*.csv`, `robustness*.csv` | 34 | history-size, nonlinear imputer (H3), adaptive policy, robustness switches |

## Failed or discarded runs and resource use
* Exporter 32 first ran as one job and was killed (exit 137, out of memory at 4096 MB) after writing `curves.csv` and `reference.csv`; per-split tables of all runs were held as float64/object. Fixed by category/float32 dtypes (commit df4f43f) and by running the sections as three jobs (above). `curves.csv` and `reference.csv` in `results/` come from that first job, which ran before the dtype change (the change does not touch the exporter's logic; the per-model means are accumulated in float64).
* An earlier memory probe with `/usr/bin/time` failed (exit 127: not installed). An earlier job reported "2 process(es) killed at 4096 MB" (memory limit of the job); the affected run was rerun.
* Early failures, all fixed and rerun: extraction jobs (path error; OLL extraction found no models until fixed), MP rank count with a spurious +1, theory-check job on OLL group targets (candidate set smaller than k, guard added), exporter `KeyError: 'cover90_conf'` (`col in x.columns` guard). Run directories v2/v3/v4 were deleted and rerun after metrics were added (top-10, conformal, bound, rank_eff) or the protocol changed to the fixed target set (deviation 1). `synth_true.parquet`/`synth_cv.parquet` (equal-psi grid) were superseded (deviation 11).
* Run times on the shared host: Setting B 10-16 min per split (14 selectors x 6 imputers, FA with missing data); rank check 20 repeats 35 min (MTEB A) and 48 min (OLL); exporter 33 5 s, 34 15 s; exporter 32 curves/reference about 11 min. Durations of the other jobs (dense A, OLL, ablations) depend on the load of the shared host and are in the world's job log; they are not reproduced here.
* Deviations from the Brief/protocol (fixed target set, floor in hindsight, B = 1000, OLL subsample, Setting B sizes, adaptive heuristic, ablation scope, whitened rank count) are in `code/docs/deviations.md`.

## Reading the results honestly
Family, temporal (3 cuts) and Setting-B family/group splits have few splits and are descriptive. H1 fails on Setting B and on MTEB A temporal; the H1 rank clause on the whitened count fails on MTEB A at every history size (see `rank.csv`). H5's plug-in prediction fails; the finite-history-corrected prediction passes only with CV rank (see `synthetic_h5_summary.csv`). H3 fails on MTEB A in two ways (`ablation_nonlinear_paired.csv`, `ablation_adaptive_paired.csv`; sign: diff = FA minus other, positive = the other has the smaller RMSE): kNN beats FA at k = 2/5/12 (diff +0.046/+0.036/+0.018 standardised RMSE, 95% intervals exclude 0, vanishing by k = 20) and forest beats FA at k = 2/5 (+0.042/+0.034) on the greedy-A set; on OLL v1 the kNN-variance adaptive policy beats the fixed greedy set at k = 2 (-0.010) although it is worse at k >= 5 and worse everywhere on MTEB A. kNN (K by leave-one-out on the history), forest (by out-of-bag error on the history), ridge and FA (rank by held-out likelihood) are all tuned on the history only. The nonlinear imputers were run on MTEB A only, not on B or OLL. An earlier statement from the B = 200 preview that no nonlinear method beats FA was wrong and is withdrawn. None of this is hidden in the files: the pass/fail flags are columns.

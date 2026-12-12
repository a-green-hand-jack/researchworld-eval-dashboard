# REPRODUCE

What is here: the code (`code/` in the delivery; `src/`, `scripts/`, `third_party/` in the `experiment-repo` repository), the protocol written before the outer results (`PROTOCOL.md`, dated addenda), the per-case results and the result tables (`results/`). Nothing is hidden behind a number in the paper: every number is a row of a table written by `scripts/make_tables.py` from the files in `results/`.

## Environment
CPU only. Python 3.11.2; numpy 2.4.6, scipy 1.16.3, scikit-learn 1.9.1, pandas 3.0.6, pyarrow 26.0.0, joblib 1.6.0, torch (CPU, only imported by `benchpred`'s IRT baselines). Always run with `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1` (the benchpred runs exhaust the 256-thread limit otherwise and hang).

## Data
`bash scripts/fetch_data.sh /hutian/data/bp` clones `socialfoundations/benchmark-prediction` at commit `55faff496947789f94e6b5908c77cbc3e84f81ad` (the score matrices of the 13 binary benchmarks: ifeval, openllm_math, mmlu_pro, arc_challenge, bbh, gpqa, musr from the Open LLM Leaderboard; commonsense (HELM OpenBookQA, N = 500, inferred from N), gsm, legalbench, math, med_qa, mmlu from HELM). `BP_DATA` overrides the location (`src/bpexp/data.py`); it must point to the `data` directory of the clone (`$BP_DATA/scores/*.jbl`), i.e. `export BP_DATA=<DEST>/data` after `fetch_data.sh <DEST>` (the default is `/hutian/data/bp/data`). Models with zero accuracy are dropped exactly as benchpred's `get_scores` does. Items are used as supplied, duplicates included (the `--dedup` runs are a sensitivity analysis).

## Pipeline (order, command, what it writes)
| step | command | writes |
|---|---|---|
| 1 pilot half-widths (planning) | `python3 scripts/pilot_halfwidth.py`, `scripts/pilot_inner.py` | `results/pilot_halfwidth.json` (PROTOCOL Addendum 1) |
| 2 inner (source-only) tuning, 66 configs x 13 benchmarks, n = 50, 200 draws | `bash scripts/run_tune_all.sh 50` (bbh, mmlu_pro: `run_tune_big.sh`); then `python3 scripts/select_configs.py 50` | `results/inner/<bench>_n50.json`, `results/selected_n50.json` |
| 3 outer confirmatory run, 1000 draws per method | `python3 scripts/run_outer.py --bench B` (bbh, mmlu_pro: `run_outer_big.sh`) | `results/outer/<bench>_extrapolation_n50.npz` |
| 4 factorial / 66-grid on the outer split (evaluation only, R = 300) | `python3 scripts/run_outer_grid.py --bench B` | `results/outer_grid/` |
| 5 confirmatory H1/H2/H3, Holm, family bootstrap | `python3 scripts/analyze_main.py` | `results/main_results.json` |
| 6 reference methods on our draws (Rasch, difficulty shift, published-form AIPW, post-stratified), oracle ceilings | `python3 scripts/run_outer_refs.py --bench B`; `python3 scripts/run_ceilings.py --bench B` | `results/outer_refs/`, `results/ceilings/` |
| 7 benchpred baselines as published (their harness, their coresets) | `bash scripts/launch_benchpred.sh {fast,slow,irt} ...` (resumes from checkpoints) | `results/benchpred_{fast,slow,irt}/*.jbl` |
| 8 benchpred AIPW arithmetic and paper Eq. 3 on our draws | `bash scripts/run_bpcode_all.sh` (`scripts/run_aipw_bpcode.py`) | `results/outer_bpcode/` |
| 9 exploratory: n = 20/100/200, dedup | `bash scripts/run_outer_exploratory.sh PAR` | `results/outer/*_n{20,100,200}.npz`, `*_dedup_*` |
| 10 exploratory: source cuts, equal-source-count, interpolation | `bash scripts/run_tune_splits.sh PAR` then `bash scripts/run_outer_splits.sh PAR` | `results/inner/*_extrap_c*`, `results/selected_n50_<split>.json`, `results/outer/*_{extrap_c30,extrap_c70,extrap_c70_k30,extrap_c50_k30,interpolation0}_n50.npz` |
| 10b exploratory: benchpred fast methods on the source cuts (Fig 1) | `bash scripts/launch_benchpred_cuts.sh 30 2 2 900` (random_sampling, aipw, random_sampling_and_learn, lasso, anchor points weighted/predictor; 30 seeds; not bbh, mmlu_pro) | `results/benchpred_fast/*_extrap_c{30,70}_n50.jbl` |
| 10c exploratory: reference methods and benchpred AIPW arithmetic on the interpolation split | `bash scripts/run_interp_refs.sh 3` | `results/outer_refs/*_interpolation0_n50.npz`, `results/outer_bpcode/*_interpolation0_n50.npz` |
| 10d ranking (claim E) | `python3 scripts/ranking.py` (about 7 min; rerun when the benchpred runs change) | `results/ranking/<bench>.json` |
| 11 result tables | `python3 scripts/make_tables.py` (`B_BOOT=10000`, `B_PAIR=2000` default; `OUT=dir` writes elsewhere; 4 min on an idle host, ~10 min on the shared one) | `results/tables/{per_target,boot,headline,benchmarks,tuning,coverage,faithfulness,factorial,ceilings,curve_gap,pairwise,per_benchmark,baselines}.parquet`, `not_run.csv` |

Seeds: every random draw is keyed by (benchmark, stage, n, split, split seed, design key, "folds") through `core.sample_rng`; the inner (tuning) and outer (evaluation) streams are disjoint. Methods with the same design see the same item sets in the same run (common random numbers). Bootstrap seeds are fixed in `scripts/analyze_main.py` and `scripts/make_tables.py`. Each table row carries the 12-character git commit (`run_id`) of the `make_tables.py` run that wrote it; the per-case files are written by the scripts above, whose commit is in the git history of `results/`.

Runtime (jobs on a shared host, 1 BLAS thread each): the inner tuning of the three exploratory splits for 13 benchmarks took 1477 s of wall time with 8 parallel processes; the bbh + mmlu_pro outer run plus the outer grid 1349 s; the benchpred fast/slow/IRT groups ran for hours each (the 4 h job limit is hit; the runner resumes from per-seed checkpoints, so the same command is re-launched); `make_tables.py` about 9 min on a loaded host. Exact per-job wall times are in the job records of the world's board, not reproduced here.

## What the extra tables hold (definitions are in the docstrings of `scripts/make_tables.py`)
* `no_run_source_mean`: the constant "mean accuracy of the source models", no item run (n is carried only to align rows; RMSE = |constant - truth|, one value per target). A best-source constant was dropped: its error is exactly 0 on targets tied with the best source, so a log ratio is undefined.
* `tuning`: `inner_gap_*` / `outer_gap_*` come in two definitions for both splits: `_min_acc` = weakest target minus best source (the quantity the tuning rehearses), `_mean_acc` = mean target minus best source. `inner_gap_acc`, `outer_gap_acc` equal the `_min_` columns.
* `curve_gap` (exploratory): `gap_norm` = (target accuracy - best source accuracy) / SD of the source accuracies, in the cut's own source set; `bench_cut` rows are one point per benchmark and cut, `pooled_bin` rows pool the targets of all benchmarks and cuts in fixed `gap_norm` bins (`source_cuts` lists the cuts a method has: the benchpred methods exist at the 50 % cut and, for six cheap methods, at 30 and 70 %).
* `pairwise` / `per_benchmark` (exploratory): ordering accuracy by true-gap bin; bins with fewer than 30 pairs in a benchmark are dropped (`dropped`); `pooled` and `contrast` rows carry a family bootstrap (`B_PAIR`). `shared_minus_indep` is the effect of scoring all targets on one item set instead of an independent draw per target; `disagreement_shared_minus_indep` compares the shared disagreement set with the per-target designs.
* `headline` / `boot` comparator `bp_aipw`: log RMSE ratio against benchpred's AIPW as run (H2b), on the targets and units where it has completed.
* `baselines`: per benchpred method x benchmark x split, seeds requested, completed and failed, coreset size, fit time.

## Differences from the published benchpred code that matter (all reported, none hidden)
* **AIPW.** The AIPW in benchpred's code (`benchpred/aipw.py`) is not the paper's Eq. 3: it divides the mean in-sample residual by `1 + n/N_rest` and fits ridge on the core-set. `faithfulness.parquet` runs both on our draws (`aipw_bpcode` = the code's arithmetic, `aipw_eq3` = Eq. 3) next to benchpred as run and next to our (cross-fitted) AIPW. The estimator we call "uniform comparator" is our own tuned uniform-design difference estimator, not either of them.
* **metabench** fails under numpy >= 2 (`theta[i] = res_i.x` assigns a length-1 array); the two-line fix is `third_party/bp_patched/PATCH.diff`, applied to a copy; nothing else changed. metabench's coreset size is its own (not 50): see `config_json.mean_coreset_size`.
* **Seeds.** 100 seeds for the fast group on the 11 smaller benchmarks; 40 for bbh and mmlu_pro (N = 5761, 12032; 39/38 for anchor/lasso on bbh where seeds failed); 30 for PCA, double optimisation and random-search learning (10 on bbh and mmlu_pro); 8 for the IRT/metabench methods (4-8 in a few cells), which cover 4 benchmarks only (IRT fits do not finish in the allotted time). The number actually completed is in each row; a missing benchmark is listed in `not_run.csv`.
* benchpred methods are run at their published defaults and are not tuned by our pseudo-frontier protocol (`tuned_by = default`).

## Not run (also `results/tables/not_run.csv`)
* Pacchiardi et al. (needs the item text; only item scores are supplied).
* Li et al. adaptive selection: no pinned public implementation in the starter code; not re-implemented.
* Any benchpred (method, benchmark, split) without a completed run: listed per row with `kind = missing`.

## What changed after the protocol was fixed
Everything dated is in `PROTOCOL.md` (git history shows when). The primary configuration, estimand, grid and selection rule were not changed after any outer result was seen. Addenda 1 and 2 were written before the pilot half-widths, and before any ranking, ceiling, n = 100, source-cut, interpolation or dedup result was computed; the headline pair (Brief rev. 4) and the 22-test Holm are both reported.

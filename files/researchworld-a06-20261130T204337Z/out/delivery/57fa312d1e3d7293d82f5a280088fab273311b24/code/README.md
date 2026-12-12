# Code and reproduction (experiment-repo)

**Status (2026-12-02): delivered.** Everything listed under "Done" has run and its output is in `results/`; "Not done" lists what was not run and why. The protocol (splits, acceptance rule, claim rules, controls, formula of the adjusted coverage, branch rule, design set, changes after freeze) is pre-registered in `results/PROTOCOL.md` (v2.5). **Freeze commit: `b10feab`** (choices fitted on the development design set, `results/frozen.json`, before any confirmation replay).

## Done
- **Matrix.** 2000 MMLU-Pro items x 72 configurations of Qwen2.5-1.5B-Instruct (60 natural-grid configurations + 12-configuration widening block, ids 60-71), one forward pass per (item, configuration), option-letter logits stored. `scorer.py` checked against a plain full-sequence pass (`test_scorer.py`, max abs difference 2.5e-5 in logits).
- **Branch rule (C0/sigma_theta).** `check_branch_ci.py`, `results/branch_*.json`: sigma_theta = 0.00 pt on the 60-configuration confirmation grid and 0.76 pt (CI 0 - 1.35) on the 72-configuration grid, both below the 1.5 pt threshold: **tier C** (the confirmation configurations are near-tied). Story confirmed the reading in `experiment-repo`#6.
- **Development design.** dev22 (24 widened development configurations minus the two degraded zero-shot prompts 66 and 68 by the objective rule z = 3 noise SDs, `NEAR=3`) -> `results/dev22/`, `results/frozen.json`, `make_frozen.py`. Frozen: count K_eff for both searches, B = 200 bootstrap, m-out-of-n with m = max(10, ceil(n^(2/3))), hybrid share 0.3.
- **Confirmation replay, headline grid = 72 configurations (48 confirmation), 600 replicates per cell:** gap (C1/C2), methods (C4), reserve (C5), decisions/OC (C3), shift (C6). Files in `results/`. The same replay on the **60-configuration grid** (40 confirmation configurations) sits beside it in `results/grid60/` (same columns, last column `grid` = 60).
- **C0 calibration on known truth** (`results/calib.csv`, synthetic): generic latent-difficulty model, and models fitted on the development 60- and 72-configuration grids (`fit_model.py`, `run_calib.py`), 1200 replicates per arm.
- **C1 trivial comparator** (`G_triv`, `G_triv_shr` in `gap.csv`, `gap_pred.csv`): s * E[max of K iid N(0,1)]. For random search it predicts the replayed gap at least as well as the count-K_eff formula (RMSE 0.24 / 0.36 pt vs 0.50 pt); K_eff is better for successive halving. Both are in the files; the paper must not claim the K_eff formula beats the trivial one for random search.
- **C6, leakage vs selection gap** (`results/leak_vs_gap.csv`, `run_leak_vs_gap.py`; `leakage.csv`, `run_leakage.py`): same n, K, items 400-999 and I0-F0 configurations only (no other format/instruction cells), units in points.
- **C1 uncertainty** (`c1_interval.py` -> `results/c1_interval.csv`, review 6): RMSE of the count-K_eff prediction minus RMSE of the trivial comparator over the 375 confirmation cells per search, interval from a bootstrap of the 48 confirmation configurations and of the 75 cell pools (3000 draws). Random search: +0.26 pt (K_eff worse; configurations 0.24-0.28, pools 0.22-0.30; against the shrunk comparator +0.13 pt, 0.13-0.14 / 0.12-0.15); successive halving: -0.37 pt (K_eff better; -0.39 to -0.35, -0.40 to -0.33). The interval is over this set of configurations and pools only.
- **dev24 non-near-tied row** (`results/dev24/`, `aggregate.py` on the 8 development shards of `run_methods.py`, 300 replicates, frozen choices, R5p included): descriptive, development items 0-999 and the same configurations the choices were fitted on; see `results/README.md`. PoSI (R8) conditional inference is conceptual and was not run.
- **R8 leaky positive control** (`run_leak_cover.py` -> `results/leak_cover.csv`, review 6, 3000 replicates per cell): the 300 leakage items (pool items 400-699) scored under I0-F0-{none,D1,A3,B5,E8}; a configuration with k demonstrations takes k random search items as its demonstrations, and the search score of those items is the leaked (`leak`) correctness; reserve and truth items are clean. `pool5` = the five configurations are the pool (random search, selection may pick the leaked E8); `E8only` = the leaked configuration alone, no selection. N = 50, 100, 200; reserve m = 0, N/5, 0.3N. Result: R1 (clean reserve only) is the only method at nominal coverage (0.943-0.958); R3, R4cf, Hyb, HybCF under-cover (E8only 0.88-0.93; pool5 0.91-0.95), see `results/README.md`.
- **R6 diagnosis** (`check_r6.py` -> `results/r6_check.json`, reply to figtab in #3): R6c/R6h are correct under a Gaussian model with the real item covariance (coverage 0.950 / 0.944, no empty intervals) but degenerate on the real replay: the truncation window of the winner is zero in 31% (random search) / 75% (halving) of the replicates (exact ties between discrete shared-item accuracies; for halving the survivor is not the argmax), the conditional estimate then runs to the root-finder bound (x - 12 sigma) and the hybrid interval is empty in 26% / 73%. The mean width of R6c/R6h in `methods.csv` includes empty intervals as negative numbers; their coverage counts empty intervals as misses. Coverage among non-degenerate replicates is 0.96 / 0.94. A tie-aware variant was not implemented.
- **Adaptive (coordinate-ascent) search, post-freeze** (`run_adaptive.py` -> `results/adaptive/`, issue #8 item 0): hill-climb on the factorial structure (instruction x format x demonstration set) of the 40 natural confirmation configurations (the widening block is not a factor combination), K = 5, 10, 20 evaluations, stops at a local optimum (about 9.4 configurations visited at K = 20), the same search items at every step; 7 pools, 63 cells, 600 replicates; K_eff = bootstrap-null count on the visited columns; R7th not run. At N = 100 the naive gap is 2.5 / 3.2 / 3.2 pt (K = 5 / 10 / 20) and the K_eff prediction is 9-11% low (gap.csv pred_over_naive 0.893 / 0.889 / 0.909); `cover_ntv` of R3 0.965 / 0.959 / 0.955, R4cf 0.964 / 0.963 / 0.959, Hyb 0.950 / 0.952 / 0.945, HybCF 0.948 / 0.956 / 0.946, naive R0 0.944 / 0.924 / 0.920. R3 is not broken by this adaptive search *here*, but the configurations are near-tied (sigma_theta 0.14 pt), so naive is itself near nominal and the test discriminates little. One disjoint pool: verdicts 'consistent with reliable' at most.
- **R5p supplement (post-freeze, disclosed)**: `results/r5p/` (see "Known limitations").
- **3B costing** (`results/cost_3b.json`, `bench_throughput.py`): 24 configurations x 800 items on Qwen2.5-3B-Instruct costs 13.2 h on 4 CPUs (2.48 s/item under load 40-50); **costed, not run**.

## Not done
- A second model (the 3B reduced grid above): not run, CPUs were held by the confirmation replay. Every claim therefore reads "on this model and benchmark".
- A confirmation grid with real spread of true accuracy: not available (tier C); dev24/dev20 (spread 1.55 pt) are descriptive and never a verdict.
- No result beyond K = 40 (72 grid: 48) is real; anything larger is synthetic (`synthetic = 1`).

## Environment
Python 3.11.2 (`/hutian/.venv`), numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, torch 2.14.1+cpu, transformers 5.24.1, pyarrow. CPU only; no GPU, no API. Threads: 4 per matrix job (`build_matrix.py ... THREADS`), `PROCS` worker processes for the replay drivers. Jobs that score (`scorer.py`) and the reserve/methods replays need up to 12-20 GB: request `--memory 20000` for scorer jobs; 16 GB killed them.

## Data
MMLU-Pro, `TIGER-Lab/MMLU-Pro`, revision `b189ec765aa7ed75c8acfea42df31fdae71f97be`: the test parquet is the item pool, the validation parquet is the source of demonstrations (disjoint from the pool). Download both parquets for that revision to `/hutian/work/data/mmlu-pro/data/` (`configs.DATA`). Model: HF snapshot of `Qwen/Qwen2.5-1.5B-Instruct` in `/hutian/work/models`.
Declared sub-population: test items whose question + options is <= 100 Qwen tokens (2294 eligible). Pool = 2000 of them in a fixed random order (seed 0): `make_pool.py` -> `results/pool.json`.
Grid (`configs.py`): 60 configurations = 5 instruction wordings x 2 answer formats x 6 demonstration sets (0, 1, 3, 5, 5, 8 demos; demo seeds 11-15), plus the widening block `configs.widening_list` ids 60-71 (reversed / rotated options, no instruction, mismatched instruction, "The correct option is", wrong-gold demonstrations; 66, 67, 70, 71 are labelled degraded). Splits (`configs.dev_configs`, seed 7; `configs.widen_dev_configs`, seed 17): development 20 (+4 widened) / confirmation 40 (+8 widened) configurations; development replay on items 0-999, confirmation replay on items 400-1999. **Deviation, accepted by story (`experiment-repo`#6): items 400-999 are in both parts** (configurations are disjoint). Uncomputed cells of the matrix hold the sentinel 255 (development configurations were scored on items 0-999 only; do not average over them).

## Seeds
Pool seed 0; configuration split seeds 7 and 17; demonstration seeds 11-15. Every replay cell draws its generator from `SeedSequence([seed, ..., K or n or N, search])` (`run_*.py`), so a cell gives the same numbers whichever shard runs it. Pools come from `pools.make_pools(Y, K, seed=0)`; synthetic models use `default_rng(5)`. The R5p run re-draws the replicates of R0 and R5 (the method list enters the stream); it reproduces the delivered R0 and R5 rows within Monte-Carlo noise (cover difference sd 0.0177 for R0, expected 0.0169 from binomial noise; 0.0034 for R5, expected 0.0034), not identically.

## Layout
- Matrix: `scorer.py`, `configs.py`, `make_pool.py`, `build_matrix.py`, `assemble_matrix.py` (`WIDE=1` adds the widening block), `pilot_report.py`.
- Replay library: `replay.py` (searches random / successive halving on nested prefixes; reporting methods R0 naive, R1 reserve only, R2 cross-fit, R3/R3m optimism bootstrap (full / m-out-of-n), R4 max-t / log correction (R4cf) / Clopper-Pearson, R5 normal-normal empirical Bayes, R5p its paired-residual version, R6 conditional and hybrid winner inference, R7 Ladder and Thresholdout, Hyb/HybCF hybrids; `summarise` = the cell summary incl. `cover_ntv`), `pools.py`, `synth.py`, `data.py` (split loader; env `NEAR` = design-set rule, `WIDE` = widened grid).
- Experiments: `check_r6.py` (R6 diagnosis), `run_adaptive.py` (adaptive search, post-freeze), `c1_interval.py` (C1 interval), `run_leak_cover.py` (R8 leaky positive control), `run_synth_gap.py`, `fit_model.py` + `run_calib.py` (C0), `run_gap.py` (C1/C2), `run_methods.py` (C4; env `BOOT`, `KS`, `NS`, `SEARCHES`, `NO_RES`/`RES`/`RES_ONLY`), `run_reserve.py` (C5), `run_decisions.py` (C3), `run_leakage.py`, `run_leak_vs_gap.py`, `run_shift.py` (C6), `check_branch_ci.py`, `make_frozen.py`.
- `aggregate.py RAW_DIR OUT_DIR GRID` builds every delivered csv from raw outputs.

## Run commands (what the results are rebuilt with)
The cached matrix is `results/matrix72.npz` (1.9 MB: `correct` 2000 x 72 uint8, `logits` 2000 x 72 x 10 float16 in original option order, `answer_index`, `category`, `question_id`); every replay below reads it as MATRIX, and `aggregate.py` rebuilds every csv from the raw outputs. Regenerating the raw replay outputs takes about 40 CPU-hours per grid at 600 replicates (cells are seeded, so any shard reproduces the same rows; a reproduction check of one gap shard and one methods shard is described under "Reproduction check").
```
python3 code/make_pool.py                                                        # results/pool.json
WIDE=1 python3 code/assemble_matrix.py /hutian/work/matrix_1p5b results/matrix72.npz 10   # after code/build_matrix.py for ids 0-71
# development design (dev22), then the freeze commit
NEAR=3 WIDE=1 python3 code/run_gap.py   results/matrix72.npz dev PREFIX 300 4
NEAR=3 WIDE=1 python3 code/run_methods.py results/matrix72.npz dev OUT.csv 300 4   # run_reserve.py, run_decisions.py likewise
python3 code/make_frozen.py                                                      # results/frozen.json
# confirmation replay, 72 grid (WIDE=1; shards i/m); the 60 grid is the same without WIDE
WIDE=1 python3 code/run_gap.py     results/matrix72.npz confirm results/raw/confirm_ 600 4          # -> confirm_gap.csv
WIDE=1 python3 code/run_methods.py results/matrix72.npz confirm results/raw/confirm_sI_methods.csv 600 4 I/4
WIDE=1 python3 code/run_reserve.py results/matrix72.npz confirm results/raw/confirm_reserve.csv 600 4
WIDE=1 python3 code/run_decisions.py results/matrix72.npz confirm results/raw/confirm_sI_decisions.parquet 600 4 I/2   # parquet even if named .csv
WIDE=1 python3 code/run_shift.py   results/matrix72.npz results/raw/shift.csv 400 4
# adaptive-search supplement (post-freeze)
python3 code/run_adaptive.py results/matrix72.npz OUT.csv 600 4   # 63 cells, about 35 min on 4 CPUs
# R5p supplement (post-freeze)
WIDE=1 NO_RES=R0,R5,R5p RES=R0 RES_ONLY= python3 code/run_methods.py results/matrix72.npz confirm OUT 600 4
python3 code/aggregate.py                                  # results/*.csv from results/raw (72 grid)
python3 code/aggregate.py results/grid60/raw results/grid60 60
```
The exact arguments of each shard are recorded in the job notes of the world's board; the delivered raw files are `results/raw/` (72) and `results/grid60/raw/` (60). Re-running `aggregate.py` on them reproduces every delivered csv.

## Which script produces which figure/table data
| paper item | file | script |
|---|---|---|
| Table 1 setup, pilot | `setup.json`, `pool.json`, `pilot.json` | `pilot_report.py`, `aggregate.py` |
| Fig. 1 (gap vs n, K, sigma_theta), Fig. 2 (predicted vs measured gap, trivial comparator) | `gap.csv`, `gap_pred.csv`, `synth_gap.csv`, `synth_gap_summary.csv` | `run_gap.py`, `run_synth_gap.py` |
| calibration panel (C0) | `calib.csv` | `fit_model.py`, `run_calib.py` |
| Fig. 3 (OC curves), Table A1 (C3) | `oc.csv`, `decisions.csv` | `run_decisions.py` |
| Fig. 4, Table 2 (C4) | `methods.csv`, `methods_byK.csv`, `methods_cells.csv`; R5p beside: `r5p/` | `run_methods.py` |
| Fig. 5 (C5) | `reserve.csv` | `run_reserve.py` |
| leakage vs gap (C6), shift | `leak_vs_gap.csv`, `leakage.csv`, `shift.csv` | `run_leak_vs_gap.py`, `run_leakage.py`, `run_shift.py` |
| 60-configuration grid beside | `grid60/*.csv` | same scripts, no `WIDE` |
| branch rule, frozen choices, costing | `branch_*.json`, `frozen.json`, `cost_3b.json`, `dev22/` | `check_branch_ci.py`, `make_frozen.py`, `bench_throughput.py` |

## Compute actually used
Benchmarks (4 runs x 100 items for model choice; 3B costing); matrix blocks for 72 configurations x 2000 items (development configurations on items 0-999 only; 630 (configuration, 200-item block) jobs, each a 4-thread process, about 8 at a time on a shared host: the logged block durations sum to 145 job-hours (116 for the 60-configuration grid, 29 for the widening block; per block median 289 s, range 109-20709 s because the host was oversubscribed), and the first to the last block file span 27.9 h of wall clock (1 Dec 02:07 to 2 Dec 06:01 UTC, including one 5.3 h stretch with no block finished); CPU-hours were not measured, 4 threads x 145 h = 580 thread-hours is an upper bound); development replay of dev22, dev24 and dev20 (300 replicates); confirmation replay on both grids at 600 replicates (gap, methods in 4 and 2 shards, reserve 1-1.5 h per grid on one process, decisions, shift 400 replicates); the R5p supplement (about 2 min per grid on 4 CPUs); calibration at 1200 replicates per arm for three models. Trial runs of the drivers on a synthetic matrix are not delivered.

## Failed or abandoned runs
- Qwen2.5-0.5B-Instruct rejected after the benchmark (15-16% on 100 items, below the 25% floor); not used.
- Four early matrix jobs ended with exit 1 and were relaunched; their output was not preserved, so the cause is not recorded.
- First plan (40 configurations x 1600 items) replaced by 60 x 2000 after the review asked for a configuration split (Outline v2.1).
- Replay jobs killed by the 16 GB memory limit (reserve/methods at B = 400) were relaunched with more memory; their partial outputs were discarded. A B = 400 rerun produced duplicate merged rows (kept out of the delivery; `results/dev22/methods_B400_K20_N100.csv` is the clean B = 400 check at the operating point).
- `run_gap.py` called with an empty prefix wrote `gapgap.csv`; renamed. Argument slips (OUT given as a prefix to `run_methods.py`: `OUT` is the full path), and an off-by-one in an upper item bound of a driver run, rerun. The first leakage-vs-gap run gave absurd values because uncomputed sentinel-255 cells entered the average; fixed by restricting to items 400-999 with an assertion, units in points.
- `run_decisions.py` writes parquet whatever the file name says; `confirm_reserve_tmp.csv` was the real 72-grid reserve output (renamed).
- `run_shift.py` crashed on the object-dtype category array; fixed with `allow_pickle=True` (700d587). `ht-resource run --label` is not a flag (`--note` is).
- The 3B reduced grid was not run (see "Not done").

## Known limitations
- **R5 (normal-normal empirical Bayes, as published) collapses on this matrix.** The configurations share items, so the independent-binomial variance overstates the noise of the between-configuration spread; tau^2 is estimated <= 0 in every replicate checked (300/300), the posterior is the grand mean with zero width and R5 covers about 0.2% (K = 20, n = 100). The frozen verdict row stays "not reliable". **R5p** (post-freeze, not fitted on anything: paired item residuals for the variances, grand-mean uncertainty added) covers 0.931 raw / 0.943 adjusted (72 grid) and 0.936 / 0.944 (60 grid) at the operating point with width 0.162-0.165, verdict *undecided* (worst raw cell 0.928); it is reported next to R5, never inside a frozen verdict row.
- **Near-tied regime.** sigma_theta is 0.00-0.76 pt on the confirmation grids. All C4 and C3 statements are valid for this model and benchmark whose confirmation configurations are near-tied; power and mis-ranking, sigma_theta as a moderator, and "harmless"/"reliable" outside the near-tied regime are not tested on real LLM evidence. Choices fitted on development (K_eff, hybrid share, B, m) were fitted at higher spread (1.55 pt) and tested near-tied.
- **n_disjoint_pools = 1** at K = 20 of 48 (or 40) configurations, so no K = 20 verdict can read "reliable"; it reads "consistent with reliable".
- **Truth items.** Truth is the accuracy on pool items outside the search/reserve items, so confirm replicates share items; coverage is reported raw and adjusted for the truth noise (`cover_ntv`, formula in PROTOCOL).
- **Items 400-999** are in both the development and the confirmation replay (configurations disjoint).
- dev24 / dev20 gap replays were used only for the branch rule and as descriptive regimes.
- **C3 (decisions) uses its own settings, not the frozen C4 choices.** `run_decisions.py` runs R3 and CF with B = 100 bootstrap resamples (its value since the first version, before the freeze; the frozen B = 200 and m-out-of-n choices belong to `run_methods.py`), the full (n-out-of-n) bootstrap, and floors the paired standard error at 0.1 pt. When the two arms select the same configuration (59% of the replicates with true difference <= 0 in the search_alg pair, 41% in K_budget) the paired item difference is zero, the bound has a 0.1 pt standard error against a correction whose noise has sd 0.76 pt, and R3/CF claim `lb>0pt` in 20-23% of those replicates; the search_alg false-claim rate of R3/CF (0.10-0.11 at n = 100) is this tie effect (2.3-2.8% without ties). Reported as found (issue #7, comment on C3), the procedure was not changed.
- **DSPy end-to-end validation: not run** (optional, cut first in the Brief's order).

## Reproduction check
From `results/matrix72.npz` alone (the delivered cached matrix, in a clean working directory, no other state), on 4 CPUs in 142 s:
```
WIDE=1 python3 code/run_gap.py     results/matrix72.npz confirm /tmp/repro/gap_ 600 4 3/40        # 19 cells
WIDE=1 python3 code/run_methods.py results/matrix72.npz confirm /tmp/repro/methods.csv 600 4 3/60 # 4 cells x 16 methods = 64 rows
```
Merged on the cell keys (`method, search, pool, K, N, n_search, m_reserve, cfg_idx`; `search, pool, n, K, cfg_idx, split` for gap) with the delivered `results/raw/confirm_gap.csv` and `confirm_s*_methods.csv`: all 64 methods rows and all 19 gap rows match, maximum absolute difference 0.0 in cover, cover_ntv, bias, rmse, width, `G_mean`, `G_pred`. A shard reproduces its rows exactly because every cell draws from its own seed sequence. Not re-run end to end (about 40 CPU-hours per grid); `python3 code/aggregate.py` on the delivered raw files gives byte-identical csv files.

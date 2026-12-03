# Reproduction guide: exact minimum-investment analysis of leaderboard aggregation rules

All numbers in the paper's results come from the scripts in this directory run on the public data below; every
script writes plain CSV under `results/`. Nothing is hand-edited. Seeds are fixed (below).

## Environment

Python 3.11.2, numpy 2.4.6, scipy 1.17.1 (HiGHS MILP via `scipy.optimize.milp`), pandas 3.0.6, pyarrow 26.0.0,
scikit-learn 1.9.1 (used only in E4). CPU only; no GPU. Scripts use `multiprocessing` (`NPROC`, default 2).
`LB_DATA` (default `/hutian/data`) is the data directory.

## Data (public; pinned)

| Source | Pin | Use |
|---|---|---|
| HELM MMLU release v1.13.0, public bucket `crfm-helm-public`, prefix `mmlu/benchmark_output/releases/v1.13.0/` | release v1.13.0 | board `helm` (79 models x 57 subjects) |
| Open LLM Leaderboard `open-llm-leaderboard/contents` (HF dataset) | commit `9c09a7cae43334062a82cb164f2ef255013dafa2`; `contents.parquet` sha256 `f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5` | boards `olb_norm` (normalised scores, main slice, 2179 models x 6 benchmarks), `olb_raw`, calibration of fine-tune gains |
| Open LLM Leaderboard `open-llm-leaderboard/results` (HF dataset) | commit `aa81ecc38fdc5708254b833923368970efdf5ef5` | board `olb_sub` (2176 models x 40 sub-tasks, raw accuracies), noise (stderr) for E6 |

`fetch_data.py DATA_DIR` downloads and checksums all files (`SHA256SUMS.json`, 304 entries; its own sha256 is
`39d3c0f1308a8674ab354de426eb24c87d12c84bd49860e978d1263c94d0099f`).
`build_olb_subtasks.py DATA/olb_results DATA/olb_subtasks.parquet` builds the sub-task table
(sha256 `cbabc0b235e4c217c49b72a2b8675aef6e08b9d83a2b782e577ff287c4023c93`; latest run per model/precision).
Licences, as found on 2026-12-03: the two Open LLM Leaderboard dataset cards (`open-llm-leaderboard/contents`, `.../results`) carry no licence field
(HF API `cardData.license` is empty), and the HELM release bucket has no licence file; the HELM code (stanford-crfm/helm) is Apache-2.0, which does not by itself
license the outputs. We therefore state no licence for the data. We used them read-only for research, redistribute none of the raw files (`fetch_data.py` downloads
them from their owners) and ship only derived CSVs (score-based prices per model name) with the code.

## Method in one paragraph

A developer raises the target model's scores on chosen tasks (cap `B` points per task, ceiling score 1; "free" = only the
ceiling) while all other models stay fixed; "first" means strictly first under the rule (slack 1e-9). Breadth K = fewest
tasks raised; depth = least total points raised; B* = least feasible per-task cap. `invest.py` solves K and depth exactly:
power means (mean, z-mean, geometric) by sorting/bisection, quantile rules (median, min) by closed forms, rank rules
(Borda, plurality, Copeland) by a MILP (HiGHS, relative gap 1e-3; plurality counts first places strictly). Solvers were
verified against brute force on 1828 small cases (+660 bundled cases), 0 mismatches (`tests/test_invest.py`).
Two modes: `own` (rivals = all other models) and `common` (fixed incumbent set: top-10 on HELM, top-30 on OLB, plus the target).

## Seeds, assumptions, caveats

* Seed 20261129 (E2 subset draws use +1; bootstrap seed 0 by default, `stats_utils.py`). Cluster bootstrap: families (HELM: first
  token of the model name; OLB: owner prefix), 2000 resamples, percentile 95% intervals.
* MIP gap tolerance 1e-3 (relative): rank-rule K is optimal within the incumbent gap reported in the CSV column `status`.
* E6 treats task-score errors as independent across tasks and models (binomial SE for HELM; the `results` stderr for OLB;
  IFEval n = 541 prompts / 834 instructions assumed from the public benchmark sizes).
* Bundled plans lift all sub-tasks of a benchmark by one amount. They reproduce the board's benchmark score exactly for IFEval,
  BBH, MUSR, MMLU-PRO; GPQA only when sub-tasks are item-weighted; MATH Lvl 5 under neither rule (`results/summary/bundled_vs_board_benchmark_scores.csv`).
  Bundled K counts benchmarks, free K counts sub-tasks.
* The `olb_sub` board uses raw accuracies (not the leaderboard's normalised scores).
* The fine-tune calibration (`calibration.py`) has few large-parent pairs (49 pairs, 9 bases in the >30B bucket); it is not
  representative of top-30 targets.

## Commands (run from `code/`; `R=../results`)

```
python3 fetch_data.py /hutian/data
python3 build_olb_subtasks.py /hutian/data/olb_results /hutian/data/olb_subtasks.parquet
python3 tests/test_invest.py                                   # solver correctness vs brute force (no pytest needed); in experiment-repo the file is ../tests/test_invest.py
python3 calibration.py $R                                      # calibration_*.csv
# E1 (prices of first place), one call per board:   BOARD in helm olb_norm olb_sub (olb_raw, olb_norm_all: sensitivity)
python3 run_e1.py $BOARD $R/e1
python3 analyze_e1.py $R/e1 $R/summary own ; python3 analyze_e1.py $R/e1 $R/summary common
python3 run_e1.py olb_norm_all $R/e1_variants ; python3 run_e1.py olb_raw $R/e1_variants      # slice sensitivity
python3 analyze_e1.py $R/e1_variants $R/summary/e1_variants own ; python3 analyze_e1.py $R/e1_variants $R/summary/e1_variants common ; python3 analyze_e1_variants.py $R/summary
python3 analyze_e3.py $R/e1 $R/summary ; python3 analyze_e4.py $R/summary/r3_gap_data.csv $R/summary
# R1 / R2 / R3
python3 run_r1.py $BOARD $R/r1 ;  MODE=common python3 run_r1.py $BOARD $R/r1   ;  python3 analyze_r1.py $R/r1 $R/summary ; python3 analyze_r1_table.py $R/summary ; python3 export_per_target.py $R/e1 $R/summary/e1_per_target_free.csv
# E2 / R4 (number of tasks)
python3 run_e2.py helm_subsets $R/e2 ; python3 run_e2.py olb_levels $R/e2/olb_cheap mean zmean median min plural
python3 run_e2.py olb_levels $R/e2/olb_rank borda copeland   # BGRID 10,20 (B grid in env)
python3 run_e2.py olb_subsets $R/e2/olb_subsets ; python3 analyze_e2.py <e2 csv> <outdir>   # HELM: $R/e2/e2_helm_subsets.csv -> $R/summary/e2_helm_subsets ; python3 analyze_e6.py $R/e6 $R/summary
python3 analyze_e2_levels.py $R/e2/olb_cheap/e2_olb_levels.csv $R/e2/olb_rank/e2_olb_levels.csv $R/summary
# R5 units, E6 noise, bundled plans, calibrated caps, B_plaus
python3 run_r5.py $BOARD $R/r5 ; python3 analyze_r5.py $R/r5 $R/summary
python3 run_e6.py $R/e6 ; python3 run_bundled.py $R/bundled mean zmean median min plural ; BGRID=10,100 BSTAR=0 python3 run_bundled.py $R/bundled borda copeland ; python3 analyze_bundled.py $R/bundled $R/summary ; python3 check_bench_scores.py $R/summary/bundled_vs_board_benchmark_scores.csv
python3 run_calcap.py $R/calcap ; python3 analyze_calcap.py $R/calcap/calcap_olb_norm.csv $R/summary ; python3 analyze_bplaus.py $R/summary
# R6 (breadth versus B, closed form, B_x, B_plaus)
python3 run_r6.py $BOARD $R/r6 ; MODE=common python3 run_r6.py $BOARD $R/r6
BGRID=bplaus python3 run_r6.py $BOARD $R/r6_bplaus
python3 analyze_r6.py $R/r6 $R/e1 $R/summary
python3 analyze_r6_kvsB.py $R/r6 $R/summary          # r6d (K vs B per rule), r6e (count vs mean at B_plaus), r6f (B_x with free-cap K vs K(B) on the grid)
# E5 (developer strategies)
python3 run_e5.py $BOARD $R/e5 ; python3 analyze_e5.py $R/e5 $R/e1 $R/summary
# E7 (frontier caps C1 / size-matched C2)
python3 run_e7.py olb_norm $R/e7 ; python3 run_e7.py olb_sub $R/e7 ; python3 analyze_e7.py $R/e7 $R/e1 $R/summary/e7
```

Rank-rule runs are the expensive ones (MILP): Borda on HELM ~26 CPU-min per E1 grid, Borda/Copeland on OLB 10-15 CPU-min
per rule and mode; everything else runs in seconds to a few minutes per board on 2 CPUs.

## Script -> output map

| Script | Output (`results/...`) | Paper item |
|---|---|---|
| `run_e1.py`, `analyze_e1.py` | `e1/*.csv`, `summary/e1_price_table*.csv`, `e1_pairwise_rules*.csv`, `r2_dominance*.csv`, `r3_*.csv` | E1 price tables, R2, R3 |
| `analyze_e3.py` | `summary/e3_price_vs_B.csv`, `e3_frontier.csv` | E3 price-vs-B and frontiers |
| `analyze_e4.py` | `summary/e4_predictors.csv` | E4 predictors |
| `run_r1.py`, `analyze_r1.py`, `analyze_r1_table.py` | `r1/`, `summary/r1_verdicts.csv`, `summary/r1_verdicts_by_B.csv` | R1 (pre-registered); the second file is one row per board × mode × rule with the verdicts at B0, 8×B0 and free caps |
| `export_per_target.py` | `summary/e1_per_target_free.csv` | per-target free-cap prices for the appendix |
| `run_e2.py`, `analyze_e2.py` | `e2/`, `summary/e2_helm_subsets/`, `summary/e2_olb_subsets/`, `r4_*` | E2, R4 (HELM and OLB subject/benchmark subsets); `r4_ratio_by_m_B.csv` (per B, group, m: mean ratio, bootstrap CI over draws, share of targets feasible under all rules) and `depth_per_task_by_m.csv` (per rule, B, m: median depth per task over feasible (draw, target), bootstrap CI over draws) |
| `analyze_e2_levels.py` | `summary/r4_olb_levels_*.csv` | R4 at OLB m=6 vs m=40; `_depth.csv` and `_ratio_ci.csv` carry family-cluster bootstrap CIs over the 29 paired targets |
| `run_r5.py`, `analyze_r5.py` | `r5/`, `summary/r5_*` | R5 units |
| `run_e6.py`, `analyze_e6.py` | `e6/`, `summary/e6_summary.csv`, `summary/e6_margin_by_c.csv` | E6 noise: P(first) and the price of a confident first place |
| `run_bundled.py`, `analyze_bundled.py`, `check_bench_scores.py` | `bundled/`, `summary/bundled_summary.csv`, `summary/bundled_vs_board_benchmark_scores.csv` | plan granularity |
| `run_r6.py`, `analyze_r6.py`, `analyze_r6_kvsB.py` | `r6/`, `r6_bplaus/`, `summary/r6*.csv` | R6 (key test); `r6d`, `r6e`, `r6f` follow-up: breadth of count rules is not flat in B |
| `calibration.py`, `analyze_bplaus.py` | `calibration_*.csv`, `summary/calibration_bplaus.csv` | plausible gains |
| `run_calcap.py`, `analyze_calcap.py` | `calcap/`, `summary/calcap_summary.csv` | calibrated per-task caps |
| `run_e5.py`, `analyze_e5.py` | `e5/`, `summary/e5_*.csv` | E5 developer strategies |
| `run_e1.py olb_norm_all/olb_raw`, `analyze_e1_variants.py` | `e1_variants/`, `summary/e1_variants/` | slice sensitivity of E1 |
| `run_e7.py`, `analyze_e7.py` | `e7/`, `summary/e7/` | E7 cap types (C1, size-matched C2) |
| `analyze_e1_boards.py` | (helper module: `board_matrix`, imported by `analyze_e1.py`, `analyze_e4.py`) | |

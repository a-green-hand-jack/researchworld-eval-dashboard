# REPRODUCE.md — predicting a model's full-benchmark score from k items

Status: the grid, the tidy files and the sensitivity analyses named below are complete; the `benchpred` check is complete only as stated in §4b.
Everything below describes code in `code/` and results in `results/`; no number in the paper may come from anywhere else.

## 1. Data (frozen)
- Source: `github.com/socialfoundations/benchmark-prediction`, commit `55faff496947789f94e6b5908c77cbc3e84f81ad` (the commit named in the
  task's `data.md`). Only `data/scores/*.jbl` and the model lists `data/*_model_list.txt`, `data/scores/*_models.jbl` are read by our code.
  The repository's README and everything that discusses or cites the study the task forbids us to read were **not** read.
  Clone: `git clone <url> /hutian/data/bp && git -C /hutian/data/bp checkout 55faff49…` (`BP_SCORES` overrides the scores directory).
- 13 benchmarks: Open-LLM `arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math`, HELM `commonsense gsm legalbench math med_qa mmlu`.
  Matrices have dtypes bool/int64/float64; `code/bpred/data.py:load` casts every matrix explicitly to 0/1 `uint8` (`>0.5`). No NaN.
- Duplicate model rows are merged (first occurrence kept). Unique rows: arc 209 (218 raw), bbh 425 (446), gpqa 424, ifeval 427, mmlu_pro 425,
  musr 427, openllm_math 375 (447), commonsense 82, gsm 83, legalbench 79, math 83, med_qa 82, mmlu 82.
- Model identity: Open-LLM benchmarks carry `<bench>_models.jbl` name lists (names can repeat); HELM names come from `helm_model_list.txt`
  (83 names, no trailing newline, so `wc -l` says 82). `legalbench` has 79 rows and no name list, so each of its models is its own family
  (`unnamed/i`): its family bootstrap is a model bootstrap and its interpolation split can put siblings on both sides.
- **Family** = org + first name token with trailing digits stripped (`code/bpred/data.py:family_of`), e.g. `qwen/qwen`. This is a heuristic;
  cross-organisation near-duplicates (fine-tunes, merges) are not caught. Sensitivity: blocking by organisation only (stricter) leaves the headline numbers within the CI of the default (§4a).

## 2. Environment
Python 3.11.2, numpy 2.4.6, scipy 1.16.3, pandas 3.0.6, scikit-learn 1.9.1, torch 2.14.1 (CPU), joblib 1.6.0; for the `benchpred` check also
`kmedoids 0.5.5, pygam 0.12.0, pyro-ppl 1.9.2, pydantic 2.14.4, typer 0.29.3, datasets 5.2.0` (`code/requirements.txt`). CPU only.
`benchpred` pins numpy 1.26.4; under numpy>=2 its metabench code fails on `arr[i] = res.x` (size-1 array), so
`code/scripts/benchpred_check.py` re-executes that module with `res.x[0]` (identical semantics to numpy 1.26). Nothing else is modified.

## 3. Protocol in one paragraph
Per (benchmark, split, S, partition): split the unique models into sources and targets by family; tune every method's hyper-parameters on the
sources only (grouped 4-fold cross-validation over source families; for the extrapolation split one fold "top 20 % of sources by accuracy held out");
then, for every k in {10,20,50,100,200} (k <= N/4), draw R=50 item subsets (the same subset for all targets and shared across methods per draw
index: common random numbers) and predict every target's **full** N-item score (the k sampled items are part of the N). Truth = target's
mean over all N items. Splits: `interp` (family-blocked, 25 % of models as targets, sources = the rest), `interp_random` (random models:
the optimistic reference), `extrap` (85 % of families form the pool; the top-20 % models by accuracy are targets; sources are strictly lower in accuracy and outside the target families).
`S` = number of sources: all, or a family-wise subsample of 100/30/10. Statistics: `code/bpred/analysis.py`
(MAE, RMSE, bias, ESS = N s²/(N·MSE + s²) with s² the finite-population variance of the target's N outcomes, ESS ratio = ESS/k truncated at N/k and flagged;
Kendall tau-b, Spearman, close-pair (|Δ| ≤ 0.02) and top-decile pairwise accuracy; family multinomial bootstrap, weights shared by all methods) and
`code/scripts/aggregate.py` (tables, contrasts, Holm).

## 4. Commands
```
python3 code/scripts/run_grid.py --bench bbh --cells interp:all:0-19 extrap:all:0-19 interp:100:0-9 interp:30:0-9 interp:10:0-9 interp_random:all:0-9
python3 code/scripts/sim_check.py                                         # known-truth simulation -> results/sim/sim_check.json
python3 code/scripts/aggregate.py --out results/tidy                      # tidy tables (B=300, B_head=2000; B_rvb=1000)
python3 code/scripts/power.py --tidy results/tidy --out results/tidy/power.csv   # power statement from the SRS arm
python3 code/scripts/leak_check.py --parts 20 --out results/tidy/leak_check.csv  # BESTK leakage positive control
```
Cells: 20 partitions for `interp`/`extrap` with all sources and for every HELM cell, 10 for the few-source and random-split cells of the Open-LLM and low-signal benchmarks (the exact lists are in the run logs; `MANIFEST.md`).
Seeds: cell seed `crc32("20260|bench|split|part")`, per-draw generators `crc32(...)`-derived, all in `code/bpred/runner.py`; bootstrap seeds in `aggregate.py`.

### 4a. Sensitivity to the family heuristic (organisation-only blocking)
```
python3 code/scripts/family_sensitivity.py --bench bbh --parts 0-19 --out /hutian/results_fs_org     # per benchmark with model names (12 of 13)
python3 code/scripts/family_sensitivity_agg.py --raw_default /hutian/results_raw --raw_org /hutian/results_fs_org --out results/sensitivity/family_org
```
### 4b. `benchpred` check (the data repository's own implementations, same partitions, `interp`, S = all, k = 50)
```
python3 code/scripts/benchpred_check.py --bench bbh --parts 0-19 --k 50 [--methods ...]        # -> results_bp/<bench>/interp_Sall_p<i>.npz
# the slow IRT methods ran in separate jobs, one partition each (--parts p-p), into their own directories:
#   --methods pirt --out /hutian/results_bp_pirt ; --methods gpirt --out /hutian/results_bp_gpirt ; --methods lasso --out /hutian/results_bp_lasso (bbh, mmlu_pro)
# metabench on bbh and mmlu_pro (and the S=30/10 cell) with --fast_metabench --out /hutian/results_bp_fast
python3 code/scripts/bp_merge.py --bp /hutian/results_bp /hutian/results_bp_fast /hutian/results_bp_pirt /hutian/results_bp_gpirt /hutian/results_bp_lasso --raw /hutian/results_raw --out /hutian/results_merged   # later directories override earlier ones
python3 code/scripts/aggregate.py --raw /hutian/results_merged --out results/tidy_bp --benches arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math commonsense gsm legalbench math med_qa mmlu   # 2 min
python3 code/scripts/benchpred_summary.py --merged /hutian/results_merged --out results/tidy_bp --B 1000   # 1 min
python3 code/scripts/bp_coreset_sizes.py --bp /hutian/results_bp /hutian/results_bp_fast /hutian/results_bp_pirt /hutian/results_bp_gpirt /hutian/results_bp_lasso --out results/tidy_bp/benchpred_coreset_sizes.csv
```
Coverage at delivery: 13 benchmarks, interp S = all, k = 50, every BP method on all 10 partitions (20 for HELM), `mmlu_pro` and `bbh` included, so every Open-LLM main row has 4 of 4 benchmarks. The first `mmlu_pro` jobs produced no output in the first compute window; `pirt`/`gpirt`/`lasso`/`metabench` on `bbh` and `mmlu_pro` were rerun one partition per job (the longest `gpirt` partitions took about 2 h of the 4 h job limit, the longest `lasso` about 1.7 h). `metabench` on `bbh` and `mmlu_pro` is the `--fast_metabench` version (column-wise forward-difference gradient with the same `maxfun` truncation; 2e-5 from the released code on `gpqa`, `legalbench`, `ifeval`, different on `bbh` partition 0), see `results/DEPARTURES.md`. The error files `benchpred_errors*.csv` are empty: no run recorded an error.
### 4c. Exploratory follow-up (Brief rev. 8-10; all post hoc)
```
python3 code/scripts/adapt_choice.py --bench bbh --cells interp:all:0-19 extrap:all:0-19 interp:100:0-9 interp:30:0-9 interp:10:0-9   # sources-only choice (ADAPT), -> results_adapt/
python3 code/scripts/run_grid.py --bench bbh --cells interp:58:0-19 --methods SRS SRS_DIFF SADE BESTK SRS_CAL_ISO --out /hutian/results_s58  # S=58 cells for the matched-S/k test
python3 code/scripts/aggregate_adapt.py --out results/tidy --only adapt,rvb,b2,hreg,sibling
```
Follow-up 2 (Brief rev. 12; exploratory):
```
python3 code/scripts/adapt4_choice.py --bench bbh --cells interp:all:0-19 extrap:all:0-19 interp:100:0-9 interp:30:0-9 interp:10:0-9   # ADAPT-4 choice, -> /hutian/results_adapt4/ (reads the ADAPT scores in /hutian/results_adapt, so run the `adapt_choice.py` line above first)
python3 code/scripts/aggregate_adapt.py --raw /hutian/results_raw --adapt /hutian/results_adapt4 --out results/tidy --cands SRS,SRS_DIFF,SADE,BESTK --aname ADAPT4 --prefix adapt4 --only adapt   # 34 min on the contended host (load average 64)
python3 code/scripts/hregime_regression.py --out results/tidy                                   # F1, about 1 min
python3 code/scripts/aggregate_extra.py --out results/tidy --B 1000                              # E1-E5 and tie fractions (reads results/tidy/cells.csv), 35 min on the contended host
```
Runtime (CPU only, one thread per cell, measured under contention on a shared host): the grid of 1160 (benchmark, split, S, partition) cells took **9.76 CPU-hours**
(sum of the wall time stored in each result file): mmlu_pro 4.12 h, bbh 1.58 h, gpqa 0.74, openllm_math 0.72, legalbench 0.45, arc_challenge 0.35, musr 0.33, med_qa 0.30, math 0.27, gsm 0.27, ifeval 0.25, commonsense 0.19, mmlu 0.17.
Median wall time of one headline partition (`interp`, S = all, all methods, five k): bbh 163 s, mmlu_pro 141 s, gpqa 38 s, legalbench 33 s, openllm_math 32 s, arc_challenge 21 s, musr 18 s, ifeval 16 s, HELM (commonsense, gsm, math, med_qa, mmlu) 6-12 s.
Peak resident memory of one headline partition (single process): mmlu_pro 3.7 GB, bbh 3.4 GB, gpqa 1.0 GB, every other benchmark below 0.8 GB.
Aggregation (`aggregate.py`, B = 300, B_head = 2000, all 13 benchmarks): 14.3 min wall on 2 CPUs on the contended host; `aggregate_adapt.py`: adapt + rvb 195 s, b2 10 s, hreg 69 s, sibling 22 s.
Further CPU time of the exploratory additions (sum of stored wall times): ADAPT nested choice 2.8 h, family-heuristic sensitivity 0.76 h, S = 58 cells 0.2 h; the `benchpred` check is much larger (about 117 CPU-h, sum of the wall time stored in the `results_bp*` files of all 13 benchmarks and both cells; by directory `results_bp_gpirt` 36 h, `results_bp_lasso` 14 h, `pirt` in `results_bp_pirt` 11 h): see 4b.
Family-heuristic sensitivity (4a), headline cell k = 50: organisation-only grouping changes the group ESS ratio of SADE from 2.24 to 2.15 (Open-LLM main), 1.53 to 1.49 (HELM without legalbench), 2.93 to 2.91 (low-signal), and of BESTK from 3.38 to 3.38, 0.81 to 0.76, 4.96 to 4.68; no ordering changes.
Reproducibility check: re-running 4 partitions of `commonsense` (interp 0-1, interp_random 0, extrap 0) in a clean directory with `run_grid.py` gives 452 arrays that are bit-identical to the stored ones, and a method-subset run (`--methods`) reproduces the full run's arrays exactly.

## 5. What is adapted (departures to read before comparing with published numbers)
Read `results/DEPARTURES.md` (protocol departures, baseline adaptations, power statement, SRS check) before comparing with published numbers.

## 6. Table/figure → code → file map
Figures and tables are produced by `figtab-repo` from the tidy files only (`results/tidy/*.csv`, schema `results/SCHEMA.md`; `results/pilot/` is HELM-only layout material, never quoted):
`cells.csv` → F2/F3/F7/T2 (group rows, `level=group`); `contrasts.csv` → T2/T3 contrasts; `decision.csv` → claim A / E decision rules; `by_distance.csv` → F5; `bias_variance.csv` → F6;
`contrasts_x2.csv`, `b2_holm.csv`, `adapt_*.csv`, `adapt4_*.csv`, `hregime*.csv`, `extra_*.csv`, `sibling_split.csv`, `tidy_bp/benchpred_*.csv` → exploratory appendix tables (code per file: `results/MANIFEST.md`); `datasummary.csv` → T1; `coverage.csv` → appendix; `power.csv` (`code/scripts/power.py`) → power statement; `results/sim/sim_check.json` → known-truth check.

## 7. Forbidden-material log
The objective forbids retrieving or reading the study that first examined this question and anything citing or discussing it.
`experiment-repo` retrieved no literature at all; it cloned the data repository only for its `data/` files and inspected its `benchpred/*.py`
and `main.py` code (not its README). No encounter with the forbidden material is recorded.

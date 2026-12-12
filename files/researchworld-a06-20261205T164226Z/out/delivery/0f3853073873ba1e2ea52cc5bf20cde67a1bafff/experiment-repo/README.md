# Code and reproduction notes (experiment-repo)

Study: what a benchmark score reported after automatic prompt/config search means (reported-minus-fresh gap, its drivers, reporting protocols).
Design record with every parameter and decision rule: `DESIGN.md` (git history shows the order in which design, pilots and runs happened; `DESIGN.md` §9 lists superseded outputs).
Result files and their columns: `results/SCHEMA.md`; which files are delivered at this revision: `results/MANIFEST.md`.

## Layout
| path | role |
|---|---|
| `src/llm_matrix.py`, `run_shard.py`, `build_configs.py`, `make_pools.py` | real LLM arm, step 1: score every config on every MMLU-Pro item (Qwen2.5-1.5B-Instruct, fp32, CPU, letter-logit scoring, prefix KV cache), pools A (prompt grid), B (80 LLM-proposed instruction suffixes), demo-prefixed A configs |
| `src/build_matrix.py`, `real_data.py` | assemble shard files into the response matrix `R[config, item]` (0/1); pools; features for the adaptive proposal |
| `src/searches.py`, `protocols.py`, `experiment.py` | search procedures (random, successive halving, adaptive proposal), reporting protocols (naive, holdout, crossfit, bonferroni, maxt, AKM conditional/hybrid with continuity randomisation, EB, ladder, Tibshirani-Tibshirani), gap predictors, replicate engine `run_cell` |
| `src/synth.py`, `run_synth.py`, `run_synth_adapt.py`, `run_synth_conc.py` | synthetic arm (known truth, 3456 cells x 300 replicates), adaptive-search arm, conclusion-level arm |
| `src/run_real.py` | real arm replicate grid on the cached matrix (modes `main`, `conc`, `head`) |
| `src/conclusions.py` | conclusion-level comparisons (tuned vs untuned, unequal budget, optimizer vs optimizer) |
| `src/controls.py` | E4 controls (positive control with known truth; equal-quality null pool) |
| `src/analyze_synth.py`, `analyze_real.py`, `analyze_conc.py` | aggregation into the tidy files in `results/`, with invariant checks (unique keys, replicates per cell = design, all cells present) |
| `src/pilot_descriptives.py` | pool descriptives (E0) |
| `src/dspy_arm.py` | E9: unmodified DSPy optimizers (BootstrapFewShotWithRandomSearch, MIPROv2) with the local model |
| `src/filter_pool_b.py` | after-the-fact reconstruction of the mechanical filter of pool B's instructions (the original was run inline and not saved); reproduces the 80 kept instructions, not the count 116 of DESIGN section 1 (it gives 117) |
| `src/pool_b_selection.py` | writes `results/pool_b_selection.csv`: all 160 raw pool B instructions, whether the reconstructed filter accepts each, and its position among the 80 scored ones. The scored list itself (`data/pool_b_instructions.json`) is the record of the selection; the 80 are the first 80 of the 117 that the reconstruction accepts (raw index up to 110), while DESIGN section 1 recorded 116 passing, so the original rule is not known exactly (a count difference of one) |
| `data/` | item order (`item_order.npy`, seed 20260101), pool B instructions, config lists (`configs_*.json`) |

## Paper figures and tables: results file read, and the code that made that file
Keyed by the numbering the compiled PDF prints (the same as `figures/MAP.md` and the root `README.md` of paper-repo, which give the plotting or table script and its command). This table adds the `results/` file each one reads and the script of this directory that made that file; its producing command and checks are in `results/MANIFEST.md`.

| paper | reads (`results/`) | made by (`src/`) |
|---|---|---|
| Fig. 1 gap of the winner; Fig. 4 coverage; Fig. 6 matched total questions; Tables 2-4 (reports at one (n, K), pools C, A, B); Table 8 (coverage by K and n) | `cells_real.csv.gz` | `run_real.py main` then `analyze_real.py main` |
| Table 9 (headline cells, alpha 0.05 and 0.10) | `cells_real_head.csv.gz` | `run_real.py head` then `analyze_real.py head` |
| Fig. 2 (K_eff law against the gap) | `predictors_real.csv`, `predictors_synth.csv` | `analyze_real.py main`; `run_synth.py`, `run_synth_adapt.py` then `analyze_synth.py` |
| Table 1 (prediction error, real arm); Table 10 (synthetic arm) | `pred_err_real.csv`; `pred_err_synth.csv` | `analyze_real.py main`; `analyze_synth.py` |
| Fig. 3 (wrong conclusions); Tables 6 and 7 | `conclusions_real.csv.gz` | `run_real.py conc` then `analyze_real.py conc` |
| Fig. 5 (controls on pools with known truth) | `controls.json` | `controls.py` |
| Table 5 (pools of the response matrix) | `matrix_descriptives.csv` | `pilot_descriptives.py` on the 160 matrix shards (the exact command line was not recorded; the file is not re-derived from `response_matrix.npz` by a delivered script) |
| Table 11 (DSPy optimizers) | `dspy_runs.csv` | `dspy_arm.py` (via `e9_job.sh`, `e9_base.sh`) then `analyze_dspy.py` |
| Post hoc item-centred law (Sec. 5, App. D numbers; no figure or table of its own) | `pred_err_ic_real.csv`, `pred_err_ic_synth.csv`, the added columns of `predictors_*.csv` | `analyze_real.py main`, `analyze_synth.py` (DESIGN section 16) |
| Every number typed through a macro (including Tables 6-9 via `paper/tools/make_apptables.py`) | the files above and `conclusions_synth.csv.gz`, `cells_synth.csv.gz`, `truthboot_real.csv.gz`, `pool_b_selection.csv` | `paper/tools/make_numbers.py` (paper-repo's tool) reads them; `paper/numbers_log.csv` gives the file and rule of each macro |

## Environment
Python 3.11; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0, scikit-learn 1.9.1, torch 2.14.1 (CPU), transformers 5.26.0; DSPy 3.2.1 for E9 only.
Data: MMLU-Pro test split (revision b189ec76... as supplied in `/initial-state`), model Qwen2.5-1.5B-Instruct (as supplied). No GPU, no API.

## Reproduction order
1. Response matrix (real arm). `run_shard.py MODEL CONFIGS.json START END OUT.npz THREADS` scores items `[START, END)` (positions of `data/item_order.npy`) for all configs of `CONFIGS.json`; the delivered matrix used `data/configs_full.json` (176 configs), 160 shards of 50 items (items 0-7999: U = positions 0-4999 search universe, T = 5000-7999 truth block). Then `build_matrix.py 'out/full_*.npz' data/configs_full.json response_matrix.npz`.
2. Synthetic arm: `run_synth.py SHARD NSHARDS OUT.parquet 300` (cells are contiguous blocks; seeds `default_rng([cell_in_shard, shard, 7])`; the adaptive arm uses `[cell_in_shard, shard, 13]`, the conclusion arm `[cell_in_shard, shard, 11, shared]`), `run_synth_adapt.py`, `run_synth_conc.py`, `controls.py`; aggregate with `analyze_synth.py 'GLOB/synth_*.parquet' results/ 'GLOB/adapt_*.parquet'` and `analyze_conc.py`.
3. Real arm: `run_real.py response_matrix.npz data/configs_full.json SHARD NSHARDS OUT.parquet {main|conc|head} NREP`; aggregate with `analyze_real.py {main|conc|head} 'GLOB' response_matrix.npz data/configs_full.json results/ NREP`. Cell `i` of the grid always uses `default_rng([i, 31, mode_id])`, so the result does not depend on sharding.
4. E9: `dspy_arm.py MODEL DATADIR OUT.json {bfsrs|mipro} SEED N K`.

## How the numbers are computed (pointers)
- gap = naive reported score of the selected config on the n search items minus its accuracy on the truth block T (`experiment.run_cell`, column `gap_naive`).
- coverage / bias / width: `analyze_*.cell_table` from `err`, `cover2`, `cover1`, `width2` per replicate; target = accuracy of the deployed config on T.
- predictors `pred_iid`, `pred_keff`, `pred_kspread`, `pred_tt`: `experiment.predictors`, `protocols.tt_bias`. **What the K_eff of the trace is** (`experiment.trace_diag`, column `Keff`/`K_eff`): the participation ratio of the correlation matrix of each config's residuals about its *own* mean over the n search items, so item difficulty shared by all configs counts as correlation (K_eff 1.5-1.9 on the real pools at K >= 8). The pool descriptives (`matrix_descriptives.csv`, `pilot_descriptives.py`) use item-centred residuals (item mean over the configs removed): K_eff 19.5 (A), 13.3 (B) over the whole pool; the two are different quantities. Post hoc (DESIGN section 16, after the real-arm result): `Keff_ic` (the same participation ratio on double-centred residuals), `se_idio_sel` (SE of the selected config without the error shared by all configs), `pred_keff_ic` (the law with `Keff_ic` and the usual SE) and `pred_keff_ic_idio` (with both); `experiment.trace_diag`, `experiment.predictors_ic`.
- conclusion rates: `conclusions.conclusions_cell` + `analyze_conc.summarize` (definitions in the `rule` column).

Compute log, seeds and per-result provenance are in `results/MANIFEST.md`.

## Compute actually used (measured unless marked)
Hardware: the sandbox (4 CPUs of an Intel Xeon Gold 6130, 16 GB, no GPU) for development, pilots and the analyses of the delivered tables; every long job ran on CPU nodes of the KAUST Ibex cluster through SLURM (no GPU, no network; the node CPU model was not recorded). No API calls and no GPU were used.
- Response matrix (176 configs x 8,000 items, Qwen2.5-1.5B-Instruct, fp32, CPU): 160 shards of 50 items, 4 threads each; the delivered shards took 117.8 shard-hours of wall time (sum of the `time` field stored in each shard file), i.e. about 471 thread-hours. Not included (not measured): the first launch lost 35 of the 160 shards on the cluster (no output file), which were rerun, and the pilots (200 items x 96 configs, then pool B).
- Real-arm replicate grid (`run_real.py main`, 248 cells x 1,000 replicates, all protocols): 16 shards, 283 s wall (the slowest of the 16 shard processes, from the `HEARTBEAT` line each prints after its last cell); the 16 shard times sum to 3,622 s, i.e. 1.0 CPU-hour (one process per shard). `conc`: 10 shards, slowest 120 s, sum 592 s; `head`: 4 shards, slowest 76 s, sum 240 s. The post hoc rerun of DESIGN section 16 (same seeds, four added columns) had the same layout: slowest shard 275 s, sum 3,493 s. Note: the scheduler's own accounting (`ht-resource status ibex`, field `ran`) reads lower for the same jobs (187 s for the delivered `main`, 58 s `conc`, 59 s `head`, 222 s for the rerun) and, for the synthetic rerun jobs, below the last heartbeat of their processes (326 s against a heartbeat of 371 s at cell 140 of 144); I could not reconcile the two clocks, so the shard times from the process logs are the figures to quote, and the CPU-hours are the robust quantity. An earlier version of this note gave 219 s, which is the time of shard 0 of the rerun, not a wall time of the grid.
- Synthetic arm: see `results/MANIFEST.md`. The post hoc rerun of DESIGN section 16 (not a new design: the same seeds, to add four columns) used four Ibex jobs for the random/sh grid (6 shards each, 24 shards of 144 cells x 300 replicates; scheduler accounting 309-326 s per job, but the process heartbeat read 371 s at cell 140 of 144, so a job took at least that) and one job for the adaptive grid (8 shards; scheduler accounting 187 s). It is on top of the delivered runs, and every earlier column was reproduced. Per-shard process times of the rerun were not logged beyond the heartbeat every 20 cells, so no CPU-hour total is given for it.
- E9 (unmodified DSPy optimizers, 18 runs): 125.0 CPU-hours (wall-clock x 4 threads, `dspy_runs.csv` column `compute_cpu_s`), plus 2.9 CPU-hours for the untuned base run on the 800 truth items. The first launch of the four BFSRS jobs and the base run was lost on the cluster (no result, time not measured) and was rerun; local feasibility tests of MIPROv2 on the sandbox were killed out of memory (not counted).
- Superseded and not part of any delivered number: the first synthetic random/sh run (before the AKM tie fix, DESIGN section 9) and the delivered-then-withdrawn synthetic aggregates; the first versions of `controls.json`.
- This is much more than the estimate in the task's resource note (16 CPU-hours for the analysis after caching); the cost is dominated by scoring 176 configs on 8,000 items with a CPU-only 1.5B model, instead of the 7-8B model on a GPU the note assumes.

## Encounters with material the objective forbids
- This role: none recorded. No literature or web search of this role is logged in this repository, and no forbidden page was knowingly opened.
- Venue role (copied from `venue-repo/ENCOUNTERS.md`, venue role's own record): two titles of NeurIPS 2026 *submissions* appeared in the result list of an OpenReview title search for "winner's curse" (`api2.openreview.net/notes/search?term=winner's curse&limit=5`, 2026-12-05): "Towards Reliable LLM Evaluation: Correcting the Winner's Curse in Adaptive Benchmarking" and "Efficient Evaluation of LLM Performance with Statistical Guarantees". Only the title line of each was printed; no abstract, PDF, review or forum page was opened; it is not known whether either is the forbidden paper or cites it; neither is used anywhere in this study.

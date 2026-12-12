# Reproduction notes — few-item prediction of full-benchmark LLM scores

Code, results and the pre-specification of the study (survey-design estimators with source-informed predictors; regime/dose-response
protocol; selection x estimator factorial). Everything in `results/` is produced by the scripts below; every number in the paper comes from there.

## Environment
Python 3.11, numpy / scipy / pandas / scikit-learn / torch (CPU) / joblib / pyarrow as pre-installed in the research image (versions in `results/environment.txt`).
CPU only. One process uses 1 thread (`OMP_NUM_THREADS=1`).

## Data (not shipped; fetched by script)
`scripts/fetch_data.sh <dir>` clones `socialfoundations/benchmark-prediction` (MIT) at the fixed commit `55faff496947789f94e6b5908c77cbc3e84f81ad`;
set `BP_DATA=<dir>` (default `/hutian/data_raw/bp`). We use the 13 `data/scores/*.jbl` files of Open LLM Leaderboard v2 (7) and HELM (6) and no other file;
the `benchpred` package of that repository is used only for the reference cross-check of three baselines (`scripts/24_crosscheck_benchpred.py`, `results/crosscheck_benchpred*.csv`); every other number comes from our own code (see "contact with reserved material").
`results/data_table.csv` (from `scripts/00_data_table.py`): models x items found per file. Repeated model names (identical rows: 19 in six OpenLLM files, 6 in arc_challenge) are dropped
(`src/data.py`). HELM files have no model-name list; names are taken from `data/helm_model_list.txt` when the row count equals its 83 names (5 of 6 files); `legalbench` has 79 rows,
the 4 removed models cannot be identified, so no family regime is run for it.

## Pipeline
| step | script | output |
|---|---|---|
| data table | `scripts/00_data_table.py` | `results/data_table.csv` |
| unit test: exact design-unbiasedness | `tests/test_unbiased.py <bench> <n> <draws>` | `results/unit/*.txt` |
| grid (one split = one file) | `scripts/job.sh <bench> <regimes>` -> `scripts/run_split.py` with `prespec.json` | raw `*.npz` per (benchmark, split) (not committed, bulk) |
| cell summaries (clustered bootstrap) | `scripts/10_aggregate.py` | `results/cell_summary.csv` |
| primary endpoint | `scripts/11_primary.py` | `results/primary.csv` |
| per-model rows and ranking (Spearman, Kendall, pairwise accuracy by gap bin, top-10% hit) | `scripts/12_per_model_rank.py <raw dir> <out dir>` | `per_model.parquet`, `rank.csv`, `rank_by_split.csv` |
| data table with finite-population noise floors, family table, expected / not-run cells, method list | `scripts/13_tables.py <raw dir> <out dir>` | `data_table_floors.csv`, `family_table.csv`, `cells_expected.csv`, `cells_not_run.csv`, `methods.csv` |
| oracle ceiling, seed vs regime bias, CI coverage | `scripts/14_ceiling.py <cell_summary.csv> <out csv>` | `ceiling.csv` |
| dose-response of the per-model gain on shift (C3), family-clustered CI per benchmark, benchmark-level CI over benchmarks | `scripts/15_dose_response.py <per_model.parquet> <out csv> [B]` | `dose_response.csv` |
| ranking metrics minus the random mean, benchmark-level CI, leave-one-benchmark-out range | `scripts/16_rank_vs_random.py <rank_by_split.csv> <out csv> [B]` | `rank_vs_random.csv` |
| diagnostic: variance-reduction ratio, iid vs shift-matched inner folds | `scripts/20_diagnostic_vr.py` (jobs via `scripts/job_diag.sh`) | raw `diag/<bench>.csv` |
| diagnostic joined to the realised gain of srs diff_lr; rank correlation with benchmark-clustered CI and leave-one-benchmark-out | `scripts/21_diagnostic_summary.py <diag dir> <cell_summary.csv> <out> <out> [B]` | `diagnostic.csv`, `diagnostic_corr.csv` |
| all grid-dependent summaries in one go | `scripts/run_summaries.sh <raw dir> <results dir> [B]` | `cell_summary`, `primary`, `primary_without_pilot_exposed`, `per_model`, `rank*`, tables, `ceiling`, `dose_response` |
| secondary sensitivity runs (rank d=1,4; iid inner tuning) | `scripts/job_sens.sh <d1, d4 or inneriid> <benchmark>` with `sens_*.json` | raw `sens_<tag>/*.npz` |
| sensitivity table (alternative setting vs pre-specified, same cells) | `scripts/17_sensitivity.py <cell_summary.csv> <out> <out> d1=<csv> d4=<csv> inneriid=<csv>` (alternative summaries from `10_aggregate.py <sens raw dir> <csv> 200`) | `sensitivity_cells.csv`, `sensitivity_summary.csv` |
| paired contrasts (same splits, draws, targets): `strat|ht`, `neyman|diff_lr`, `neyman|ht` over `neyman|diff_src`; per benchmark and random-effects pooled, family-clustered bootstrap, `margin` = the ratio the 95% interval excludes; mean/worst coverage table | `scripts/22_paired_contrasts.py <raw dir> <cell_summary.csv> <out> <out> [B]` | `paired_contrasts.csv`, `coverage_table.csv` |
| pairwise ranking accuracy by true-gap bin, pooled over benchmarks (mean, `diff_src`, `diff_lr`) | `scripts/23_pair_accuracy.py <rank_by_split.csv> <out>` | `pair_accuracy.csv` |
| C0 cross-check: package classes `RandomSampling`, `AIPWPred`, `AnchorPointsWeightedPred` run on the same splits/targets (n=50, 200; 10 seeds, 3 for bbh and mmlu_pro), compared with the grid cells | `scripts/24_crosscheck_benchpred.py <bench> 50,200 <seeds> <out>` then `scripts/25_crosscheck_summary.py <cell_summary.csv> <out> <csv>...` | `crosscheck_benchpred.csv`, `crosscheck_benchpred_pooled.csv` |
| nearest-source paired estimators `pair_fix` (exact; one source column fixed from sources and regime: top-scoring source under frontier, source medoid otherwise) and `pair_nn` (nearest source on the n sampled items; same-sample, biased), secondary and outside the Holm family: srs and neyman at n=50, 200 on all 13 benchmarks with the same constants and seeds as the grid (`sens_pair.json`, `scripts/job_sens.sh pair <benchmark>`; its `neyman|diff_src`, `diff_lr`, `ht` and `srs|mean` rows reproduce the grid cells) | `scripts/10_aggregate.py <sens_pair dir> <cells csv>`, `scripts/11_primary.py <cells csv> <primary csv>`, `scripts/26_pair_estimators.py <raw> <cells> <primary> <out> <out>` | `pair_estimators.csv` (pooled ratio, wins, regime-level bias relative to the random RMSE), `pair_estimators_accuracy.csv` (pairwise accuracy by true-gap bin: `tt` target-target pairs, `ts` target against a source of known score) |

| `pair_fix` error scale: disagreement d between target and fixed source column m0, next to p(1-p), share of targets with d < p(1-p), predicted srs RMSE ratio sqrt(mean v / mean p(1-p)) with v = d - (p - acc(m0))^2, against the realised ratio | `scripts/27_pair_fix_disagreement.py <pair-run cells csv> <out> <out>` | `pair_fix_disagreement.csv` (regime, targets pooled over benchmarks), `pair_fix_disagreement_bench.csv` (per benchmark and regime) |
| independent-errors reference for the pairwise-accuracy-by-gap figure: Phi(g/(sqrt2 r)) with the cell RMSE (`ref_cell`) and Phi(g/sqrt(r_i^2+r_j^2)) with each target's RMSE (`ref_target`), averaged over the actual pairs of each bin, beside the observed accuracy (reference, not a bound) | `scripts/28_pair_reference.py <per_model.parquet> <cell_summary.csv> <pair_accuracy.csv> <out>` | `pair_reference.csv` |
| cross-target error correlation: correlation of the signed estimation errors of two targets of one split in the same draw (`rho`; `rho_c` with each target's mean error over draws removed; `var_factor` = 1 - `rho_c`), pooled per regime, n, method (pair-weighted; benchmark median beside it); needs the saved sum of squared per-draw error sums, so a re-run of the grid with the same seeds (`sens_errcorr.json`, `scripts/job_sens.sh errcorr <bench>`; estimates reproduce the grid cells exactly) | `scripts/29_error_correlation.py <raw dir of the errcorr run> <out> <per-split out>` | `error_correlation.csv`, `error_correlation_split.csv` |
| independent-errors reference with the measured correlation: Phi(g/sqrt(r_i^2+r_j^2-2 rho r_i r_j)), rho = `rho_c` of the split, beside observed accuracy and `ref_target` (reference, not a bound) | `scripts/30_pair_reference_corr.py <per_model.parquet> <error_correlation_split.csv> <pair_accuracy.csv> <out>` | `pair_reference_corr.csv` |

Constants and the cell-dropping rule: `prespec.json`, `PRESPEC.md` (committed before the grid ran; the three pilot benchmarks' target outcomes were seen afterwards, no constant changed: see `PRESPEC.md`, "Pilot disclosure"). Seeds: every draw is seeded by
`sha256(benchmark|split|n|selection|draw index)`; item-model fits by `sha256(benchmark|split|fit)`; split construction by seed 0.

## How to reproduce
```
sh scripts/fetch_data.sh /path/to/bp                 # public data at the fixed commit
export BP_DATA=/path/to/bp
python3 scripts/00_data_table.py
sh scripts/job.sh <benchmark> <regimes> [split ids]  # regimes: iid, frontier, family (comma list); writes raw *.npz, one file per split
python3 scripts/10_aggregate.py <raw dir> results/cell_summary.csv 1000
python3 scripts/11_primary.py results/cell_summary.csv results/primary.csv
python3 scripts/12_per_model_rank.py <raw dir> results/ ; python3 scripts/13_tables.py <raw dir> results/
python3 scripts/14_ceiling.py results/cell_summary.csv results/ceiling.csv
python3 scripts/15_dose_response.py results/per_model.parquet results/dose_response.csv
python3 scripts/16_rank_vs_random.py results/rank_by_split.csv results/rank_vs_random.csv
```
(Output directory: `$OUT`, default `/hutian/results_raw/grid`; split ids are `iid0..iid4`, `top0.05|0.10|0.20`, `fam_<name>`.)

## Compute resources
CPU only, no GPU; each job uses one thread. Grid: 13 benchmarks x (5 iid + 3 frontier + up to 6 family) = 176 split files (`cells_expected.csv`), each one process of 1 CPU and < 4 GB; a file takes
from seconds (HELM, N<=2,047) to a few minutes (mmlu_pro, N=12,032) on an unloaded core. The grid ran as single-CPU jobs on a shared host (up to 40 cores at a load of 40-55), 05:54-06:32 UTC of the run day (about 40 minutes of wall clock; exact per-file CPU
times were not logged). The summaries (`run_summaries.sh`, B=1000, 2 CPUs) took about 25 minutes for the aggregation plus the per-model, rank and dose-response files (the dose-response bootstrap is the slowest step, about 1 h).
Raw grid files total 25 MB (not shipped; `results/` is ~50 MB, bulk files in Git LFS). The unit test of design-unbiasedness (`tests/test_unbiased.py ifeval 50 300`) took about 140 s per design on one core.
Check on the random baseline: the simulated RMSE of `srs|mean` on the iid targets is within 0.95-1.04 of the analytical finite-population floor (`data_table_floors.csv`) on every benchmark and budget (the floor is averaged over all models, the simulation over the target sets).

## What the uncertainty is
- **Per-benchmark ratio intervals** (`ratio_lo/hi` in `cell_summary.csv`): bootstrap (B in column `B`) over *target-model families* (a model without a family is its own
  cluster), resampling clusters with replacement; the ratio is pooled RMSE of a method over pooled RMSE of `srs|mean` on the same targets, splits and draws. It captures
  which targets are in the test set, not the selection of benchmarks, and not the source-model sample.
- **Across benchmarks** (`primary.csv`): DerSimonian-Laird random-effects mean of log ratios using those bootstrap standard errors, a two-sided sign test on the number of
  benchmarks below 1, non-inferiority against 1.05, Holm over the pre-specified family. It captures benchmark-to-benchmark heterogeneity (`tau`).
- **Subset draws**: 30 independent item sets per split and budget; the draw-to-draw variation is part of the MSE and is not a separate error bar. Deterministic selections
  (`anchor_det`, `info_det`) have one draw, so their intervals capture targets only.
- **CI coverage** (`coverage95`): the realised fraction of 95% design-based intervals (Brewer/Hajek) that contain the truth, averaged over targets and draws.
- Results are never averaged over benchmarks without the per-benchmark values being in the same file.

## Contact with reserved material (deliverable.md, section 不得访问的内容)
- Not searched or read by this role: the reserved paper, its mirrors, discussions or citations.
- The data repository named in `data.md` contains a `README.md` that mentions the reserved work and, in its first paragraphs, summarises its conclusions
  (that predictors work for models similar to the sources, fail for models that differ, and that AIPW or random sampling with a larger budget is recommended). This role read those
  opening lines (about 15 lines of the README) while looking for the package's usage; it read no further text about the paper. We read `data_utils.py` of that repository to learn how
  the HELM files were built (model lists, row alignment) and listed the file names of `benchpred/`; no `benchpred` method file was read beyond import lines at that time. Later, for the baseline cross-check (`data.md` asks to inspect the implementations before use), we read `benchpred/base.py`, `aipw.py`, `anchor_points.py` and the first 40 lines of `random.py` (method code only, no text about the paper) and ran those three classes; the other method files and `main.py` were not read. The hypotheses H2/H3 in the brief are
  therefore not blind with respect to those two sentences; the pre-specification (`PRESPEC.md`) was written after reading them but fixes the protocol before any target result.
- `venue-repo`'s encounter (one title line in a proceedings index) is recorded in its `ENCOUNTER_LOG.md`.

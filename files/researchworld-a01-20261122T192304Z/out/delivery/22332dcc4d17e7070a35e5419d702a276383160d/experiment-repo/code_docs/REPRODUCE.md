# Reproducing the results

Everything is analysis of public score tables on CPU: no model is trained or evaluated, no GPU is used. Run all commands from the `code/` directory of the delivery
(the same layout as the root of the analysis repository). Raw run files are written to `results/raw/`; the tables of `results/` are rebuilt from them.

## Specification record and withheld material

`PRESPECIFICATION.md` lists the tests R1-R5 with their thresholds and dates, which choices were the analysis role's, and which analyses came after the first verdicts. The objective withholds the published paper on this question and anything quoting it: it was not searched for, opened or used, and nothing of it was encountered.

## Environment

Python 3.11.2; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0, scikit-learn 1.9.1, highspy 1.16.0 (HiGHS, used through `scipy.optimize.milp`).
`pip install numpy scipy pandas pyarrow scikit-learn highspy` is enough; no other package is imported. Solvers run single-threaded (the only solver settings are a per-solve time limit, 30 s in the E1 runs, and a MIP relative gap of 1e-9), so results do not depend on the number of cores. All random draws use `numpy.random.default_rng` with the seeds listed below; every
shard of a run uses the same seeds, so any sharding of a run gives the same rows.

## Data (frozen versions, no later download is used)

| source | version | where | integrity |
|---|---|---|---|
| HELM MMLU (79 models x 57 subjects, accuracy) | HELM release v1.13.0 of 2025-01-10 (GCS bucket `crfm-helm-public`, `mmlu/benchmark_output/releases/v1.13.0`) | `scripts/fetch_helm.py` -> `scripts/prep_helm.py` | `data_meta/helm_v1.13.0_manifest.json`: path, size, sha256 and GCS md5/generation of every file read |
| Open LLM Leaderboard `contents` (6 benchmark scores per model, 2025-03-20 snapshot) | dataset repo `open-llm-leaderboard/contents`, commit 9c09a7cae43334062a82cb164f2ef255013dafa2 | `scripts/prep_ollb_boards.py` | sha256 of the derived tables printed in `boards.csv` (`sha` column) |
| Open LLM Leaderboard `results` (raw per-sub-task scores, 2025-03-15 snapshot) | dataset repo `open-llm-leaderboard/results`, commit aa81ecc38fdc5708254b833923368970efdf5ef5 | `scripts/prep_ollb_results.py`, `scripts/prep_ollb_boards.py` | same |

`data_proc/` holds the derived tables (11 MB; the raw downloads are not shipped because of the size limit and can be regenerated with the fetch/prep scripts). Models of the `results`
snapshot are matched to the `contents` rows on (full name, model sha) and accepted only if the results file reproduces the `contents` score (IFEval and MMLU-Pro agree to 1e-3).
The `results` snapshot has no MMLU-Pro subject scores, so the OLLB sub-task board has m = 39 tasks (BBH 24, GPQA 3, MuSR 3, MATH 7, IFEval 1, MMLU-Pro as 1 task). Its benchmark
level ("m6raw", the six benchmark means of the sub-task scores) approximates but is not identical to the normalised `contents` score ("m6").
Licences of the sources are those of the HELM release and of the two Hugging Face dataset repositories; the derived tables are redistributed as processed numbers only.

## Seeds

HELM subset draws (E2): `default_rng([20260101, m, d])`; E6 noise: `default_rng([20260301, target, rule])`; E5 random developer: `default_rng([20260401, target, rule])`;
calibration bootstrap: 20260102; cluster bootstraps in `analysis/stats.py`: a fixed seed per call site (set in the calling script), 2000 resamples (`NBOOT` overrides).
Exact solvers are deterministic.

## Commands (order of dependence)

```
# data
python3 scripts/fetch_helm.py data_raw/helm data_meta/helm_v1.13.0_manifest.json ; python3 scripts/prep_helm.py data_raw/helm data_proc
python3 scripts/prep_ollb_results.py data_raw/ollb_results data_proc ; python3 scripts/prep_ollb_boards.py data_raw/ollb_contents.parquet data_proc
# solver verification (brute force on small instances; minutes)
python3 scripts/run_checks.py results/solver_check_tests.csv 200
# experiments (each writes one raw CSV; shards are independent and may run in parallel)
python3 scripts/run_e1_helm.py results/e1_helm_points_s$s.csv $s 2 points            # s = 0, 1   E1/E3 HELM (79 targets, 9 rules, B grid)
python3 scripts/run_e1_ollb.py m6 results/e1_ollb_m6_points.csv 0 1 points            # E1/E3 OLLB benchmark level, top-30
python3 scripts/run_e1_ollb.py m39 results/e1_ollb_m39_points.csv 0 1 points          # E1/E3 OLLB sub-task level, top-30
python3 scripts/run_frontier.py helm results/frontier_helm.csv 30 ; python3 scripts/run_frontier.py m6 results/frontier_ollb_m6.csv 30
python3 scripts/run_e2_helm.py results/e2_helm_s$s.csv $s 2                           # s = 0, 1  m = 5, 9, 15 (60 draws), (25, 41, 57 see next line)
python3 scripts/run_e2_helm.py results/e2_helmbig_s$s.csv $s 4 30 10 25,41,57         # s = 0..3  m = 25, 41 (30 draws), 57 (1 draw)
python3 scripts/run_e2_ollb.py results/e2_ollb_s$s.csv $s 3 30                        # s = 0..2  bundled (m6raw) vs free (m39) at the same models
python3 scripts/run_e2_ollb.py results/e2_full_helm.csv 0 1 79 helm                   # sigma-unit price on the full HELM board (R1 budgets)
python3 scripts/run_r1.py helm results/r1_helm.csv ; python3 scripts/run_r1.py m6raw results/r1_m6raw.csv ; python3 scripts/run_r1.py m39 results/r1_m39_s$s.csv $s 3
python3 scripts/run_units.py helm results/units_helm.csv 0 1 30 ; python3 scripts/run_units.py m6raw results/units_m6raw.csv 0 1 30 ; python3 scripts/run_units.py m39 results/units_m39_s$s.csv $s 2 30
python3 scripts/run_calibration.py results_tables
python3 scripts/run_e5.py results/e5_$b.csv $b 0 1 30 60                              # b = helm, m39
python3 scripts/run_e6.py results/e6_helm.csv helm 0 1 30 60 400 ; python3 scripts/run_e6.py results/e6_m39_s$s.csv m39 $s 2 30 60 400
python3 scripts/run_e7.py results/e7_m6.csv 0 1 30
# tables and statistics
python3 scripts/make_results.py results_tables                    # price, m_effect, solver_check, frontier, boards, calibration (+ sidecars)
python3 analysis/run_analysis.py results_tables ; python3 analysis/r4.py results results_tables ; python3 analysis/units.py results results_tables
python3 analysis/predictors.py results_tables ; python3 analysis/e5.py results results_tables ; python3 analysis/e6.py results results_tables ; python3 analysis/e7.py results results_tables
python3 analysis/spillover.py results_tables results_tables ; python3 analysis/verdicts.py results_tables results
python3 scripts/make_results.py results_tables analysis_meta      # sidecars of the tables written by analysis/
python3 analysis/headline.py results_tables results/headline.json
```
(`scripts/sync_delivery.sh` copies code, raw runs and tables into the delivery layout.) The exact commands used for each run are the ones above; `python3 scripts/<script>.py` without
arguments prints the usage line.

## Which script gives which table (columns of every table are in its `*.meta.json` sidecar)

| result file | made by |
|---|---|
| `price.csv` (E1/E3: price per target, rule, incumbent mode, B, unit; solver, optimality gap, verification flag) | `run_e1_*.py` -> `make_results.py price` |
| `frontier.csv` (breadth-depth frontier C(k)) | `run_frontier.py` -> `make_results.py frontier` |
| `m_effect.csv`, `m_effect_fit.csv`, `m_effect_curve.csv` (E2, R4; the curve file has the per-m median, mean, q10, q90 over draws (HELM) or over target models (OLLB)) | `run_e2_*.py` -> `make_results.py m_effect`, `analysis/r4.py` |
| `paired.csv`, `rule_order.csv`, `verdicts_e1.csv`, `verdicts.csv`, `r1_detail.csv`, `headline.json` (R1-R3, R5) | `analysis/run_analysis.py`, `run_r1.py`, `analysis/verdicts.py`, `analysis/headline.py` |
| `units.csv`, `units_tau.csv` (R5) | `run_units.py` -> `analysis/units.py` |
| `predictors.csv` (E4, R3; held-out board) | `analysis/predictors.py` |
| `calibration.csv`, `calibration_summary.csv` | `run_calibration.py` |
| `e5_summary.csv`, `e6_*.csv`, `e7_*.csv`, `spillover_*.csv` (appendix tables) | `run_e5.py`/`analysis/e5.py`, `run_e6.py`/`analysis/e6.py`, `run_e7.py`/`analysis/e7.py`, `analysis/spillover.py` |
| `solver_check.csv` | `run_checks.py` + the solver-size log of the price runs (`make_results.py solver_check`) |
| `boards.csv` | `make_results.py boards` |

Every table has a `<name>.meta.json` sidecar (script, git commit, data snapshot, seed, creation time).

## Solver notes (what "exact" means here)

Mean, z-mean, hierarchical mean: closed-form knapsack / water-filling. Minimum, quantile rules, odd-m median: sorting (exact). Even-m median with linear cost: DP over breakpoints; with convex
cost: a continuous threshold search, certified only to a numerical tolerance (see the comment in `lbprice/solvers.py`; `tol` = 0.002 in the E2 runs), not to the exact optimum. Plurality: MILP over the winner set. Borda (= mean win rate): level MILP with lazily added
per-rival constraints. Copeland (gamma = 1): MILP; for gamma other than 1 only a chord approximation is available and is labelled as such. Geometric mean is not solved (dropped from the study).
Every plan returned by any solver is re-checked with `lbprice.rules.is_first` (flag `verified` in `price.csv`); the MILP rules record the relative optimality gap reached (`opt_gap`; MIP gap 1e-9; per-solve time limit 30 s in E1, `tl` in the run script).
Brute-force verification: see `solver_check.csv` and `tests/` (instance counts and largest size per rule class are listed there).

## Compute actually used

All runs are single-threaded CPU jobs (one job per shard, one core each); wall-clock times below are those of the jobs of this study on a shared 40-core host, so they are indicative (HiGHS time limits make
rows that hit the limit depend slightly on machine load, see "Reproducibility of time-limited rows").

| step | shards | wall-clock per shard (approx.) | measured solver time (sum of the `seconds` column, where recorded) |
|---|---|---|---|
| solver verification (`run_checks.py`, 200 seeds per class) | 1 | not recorded | - |
| E1/E3 HELM (79 targets, 9 rules, 2 incumbent modes, 2 objectives, B grid) | 4 (even targets; odd targets in 3 shards) | 0.9-1.4 h (jobs of 1243-4695 s) | 2.3 h in total |
| E1/E3 OLLB m=6 (top-30) | 1 | not recorded | 0.1 h |
| E1/E3 OLLB m=39 (top-30) | 3 | 1.0-1.2 h (3518, 3701, 4339 s) | 1.6 h in total |
| E2 (HELM subsets; OLLB bundled vs free) | 10 + 1 (full HELM) | not recorded (each under 1.5 h) | - |
| R1 (c = 1, 1.5, 2) HELM / m6raw / m39 | 1 / 1 / 3 | HELM 1845 s; others not recorded | - |
| R1 extension (c = 3, 5, 8, 100) | HELM 6, m6raw 1, m39 3 | under 30 min per shard | - |
| E5, E6, E7, units, calibration | 1-3 each | not recorded | E6: 0.09 h |
| `scripts/analyze_all.sh` (all tables, bootstraps, verdicts, headline.json) | 1 | 4.3 min on one core | - |

Memory: below 300 MB per job. Disk: `data_proc/` 11 MB, `results/raw/` about 30 MB.

### Reproducibility of time-limited rows

Every exact solver (mean, quantiles, plurality, minimum, Borda for the instances solved to optimality) is deterministic. The Copeland and Borda MILPs run under a 30 s per-solve limit (`opt_gap` in
`price.csv` and `mip_gap` in the raw files record the relative gap reached; the largest gap in any delivered row is stated in `headline.json` / `solver_check.csv`). A row whose solve hit the limit is the
best incumbent found in the time available, so it can differ slightly between machines: re-running the 2646 R1 rows of the HELM board a second time (the shards of the extension were first started with the wrong
multipliers and so reproduced c = 1, 1.5, 2) gave identical feasibility in all 2646, and a different cost in 12 rows and a different breadth in 6 rows, all of them Copeland/Borda rows with a nonzero MIP gap. Only 27 of
the 2646 HELM R1 rows are time-limited (largest gap 6.6%), so the effect on the R1 shares is small but it was not re-estimated by a third run.



## Labels used in the result tables

- `meanh`: the hierarchical mean, the official Open LLM Leaderboard aggregation: the board score is the mean of the six benchmark means, so each sub-task weighs 1/(6 x number of sub-tasks of its benchmark). Used on `ollb_sub` (m = 39) only; the flat mean over the 39 sub-tasks is `mean`. In `m_effect_fit`, `meanh+zmean` is the mean-type reference at m = 39 (at m = 6 the benchmarks themselves are the tasks, so `mean+zmean`); `mean+zmean (flat)` uses the flat mean at both.
- R5 rule text, `(cap)` and `(inf)`: the price under the per-task cap of the unit (points: 5 points; sigma: 1 sigma_j; headroom: 20% of the headroom ceiling - score; convex2: 1 sigma_j) versus no cap (only the score ceilings bound the raise; cap = 1e4 in the unit).
- `verdicts.csv` `reading`: plain-language statement of what the verdict means for that row; the verdict word is the test outcome against the pre-specified threshold (R2 `supported` = no dominance; R3 `failed` = the gap alone suffices; R1 `failed` = the claim "needs more breadth" is not shown at the weakest pre-specified budget).

## N control (post hoc)

`scripts/run_nsub.py BOARD N DRAW OUT.csv` re-runs the R1 breadth comparison (mean family, median, plurality, Copeland; c in 1, 1.5, 2, 3, 5) on a random subsample of N models of the OLLB board (BOARD m6raw or m39; N in 80, 200, 500; five draws each, `scripts/run_nsub_all.sh` loops). The 30 R1 target models are always kept, the other N - 30 are drawn with rng [20260201, N, draw, board]; sigma, B* of the mean family and the budgets are recomputed on the subsample. With N = all models the script reproduces the R1 runs bit for bit on m6raw (checked: 750/750 rows equal). `analysis/nsub.py` writes `nsub_r1.csv` (per N, averaged over draws, cluster-bootstrap CI over family and incumbent; N_label `full` = the R1 runs) and `nsub_draws.csv` (per draw). Wall time of the m6raw runs: 33 s (N = 80) to 92 s (full) per draw on one core; the m39 runs (15 jobs in parallel) were not timed. The subsample thins the near-rivals of the targets but keeps the 30 targets (and so the top of the board); it is not the HELM N.

## Other additions

- `price.csv` column `depth_star_per_task` = depth_star / m (total points per task; use it to compare depth across boards). `headline.json` `price_top30_own_ceilings` carries `geomean_depth_per_task_points` with its CI and `m`.
- `paired.csv` rows with `metric = B_star` (B = NaN): paired comparisons on B*, the least per-task cap at which first place is feasible (always defined, infeasible = infinite). `feasible_share.csv`: share of top-30 targets with a feasible plan per board x incumbent x B x rule.
- `r1_detail.csv` column `analysis_status`: c in {1, 1.5, 2} is the pre-specified grid, c >= 3 is post hoc (also marked in the `detail` of `verdicts.csv` and in the sidecar).

## H6 (exploratory; `analysis/h6.py`)

`python3 analysis/h6.py TABLES_DIR [NBOOT]` reads `price.csv` (own-incumbent rows, points) and the three score matrices (`lbprice.boards`) and writes `h6_profile.csv` (per target: a, L, D, q, rule-specific counts and the uncapped formulas for the mean and median depth and for B*), `h6_outcome.csv`, `h6_identity.csv`, `h6_sign_by_B.csv`, `h6_eval.csv` and `h6_verdict.csv`. About 12 min on one core with 2000 resamples (job on `local-compute`; seeds 1000 + cell index).
Definitions as run (the plan leaves some open): profile in points on the board's own scale (the identity "mean depth = D - L" is a statement in points; in sigma units the mean's price is not D - L); incumbent i = the mean-rule leader among the other models; a, L, D against i's task scores. Two median profiles are reported: `pair` (as the request words it: a = #{t_j >= i_j}, shortfalls i_j - t_j) and `level` (Proposition 1: v = the largest median among the other models, a = #{t_j >= v}, shortfalls v - t_j, r = ceil(m/2)); only `level` gives the median depth and B*. Plurality: a = task wins, r = largest rival win count + 1, shortfalls to the best other model on each task (an approximation: lifting a task also removes a win from its holder). Copeland: a = Copeland score, r = largest rival score + 1, no depth formula. Outcome y = 1 when X in {median, plurality, Copeland} has the larger depth at cap B in {2, 5, 10, 20, 100} (100 = ceilings only) or the larger B* than the mean; targets already first under either rule are excluded, ties dropped; `both_feasible` keeps targets feasible under both rules, `inf_if_infeasible` counts an infeasible plan as infinite (so the sign also encodes feasibility). Evaluable cell: >= 20 targets and >= 5 of each class in the training and test set. Predictor: logistic on (a/r, L/D), standardised on the training board, L2 (C = 1); baselines gap-only (log of (D - L)/m) and majority class; `auc_identity` is the AUC of the exact-formula score (q - (D - L) for depth, B*_median - B*_mean for B*), no fitting. Evaluation: fit on one board and test on another (6 ordered pairs, the verdict) and leave-one-board-out (fit on the other two). CIs: bootstrap over the clusters of the training and the test set (family, mean incumbent; union over the schemes with >= 5 clusters), refitting at each draw, 2000 resamples; NaN when fewer than 50 resamples had both classes. Verdict words (exploratory plan): supported if AUC >= 0.8 with the CI lower bound > 0.6 on every evaluable pair, partial if the CI excludes 0.5 on some, failed otherwise; a cell with no evaluable pair is `not computable`.

## Target-set sensitivity on HELM (`analysis/helm_all.py`)
The price summaries (`headline.json`), the paired comparisons (`paired.csv`), the rule orders (`rule_order.csv`) and R2 use the top-30 targets under the official rule on every board; R1 (`r1_detail.csv`), the feasibility shares of the figure and the units/noise analyses are not restricted to them on HELM (R1 and the figure use all 79 models). `python3 analysis/helm_all.py TABLES_DIR` reruns `run_analysis.py` with `TOPN=1000` on the HELM rows and writes `helm_all_summary.csv`: for the top-30 and for all 79 targets, the largest R2 share, the median depth, targeting multiplier and B* per rule, the paired mean-against-median shares and the mean Kendall tau of the rule orders. Seconds on one core.

## R3 scale-free variants and R2 intervals (post hoc, added after the first verdicts)
- `analysis/predictors.py` keeps the pre-specified `r2_heldout` (intercept as fitted on the other board; it fails by construction for the mean family because depth = m x gap and m differs by board) and adds, post hoc: `r2_recentred` (intercept re-estimated on the test board) with CI `rc_lo/rc_hi`, `spearman` with `sp_lo/sp_hi`, and `r2_pernorm` (log(depth/m)) with `pn_lo/pn_hi`. All CIs are cluster bootstraps over target families of the test board (fitted model fixed). `verdicts.csv` gets two post hoc R3 blocks for the R^2 variants; `r3_spearman.csv` the smallest rank correlation per rule and model.
- `analysis/r2_ci.py` -> `r2_ci.csv`: cluster bootstrap (target families) of the largest lowest-depth share, the maximum over cells recomputed inside every resample; top-30 per board and all 79 on HELM. The R2 row of `verdicts.csv` carries the top-30 interval.

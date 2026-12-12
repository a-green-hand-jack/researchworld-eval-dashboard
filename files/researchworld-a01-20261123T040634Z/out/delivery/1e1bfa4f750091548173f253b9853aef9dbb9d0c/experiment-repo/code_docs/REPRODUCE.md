# Reproducing the results

Everything is analysis of public score tables on CPU: no model is trained or evaluated, no GPU is used. Run all commands from the `code/` directory of the delivery
(the same layout as the root of the analysis repository). Raw run files are written to `results/raw/`; the tables of `results/` are rebuilt from them.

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
python3 scripts/run_e1_helm.py results/e1_helm_points_s0.csv 0 2 points                # even-index targets of the 79 (E1/E3 HELM, 9 rules, B grid)
for s in 1 3 5 7; do python3 scripts/run_e1_helm.py results/e1_helm_points_s1of8_$s.csv $s 8 points; done   # odd-index targets (sharding does not change rows)
python3 scripts/run_e1_ollb.py m6 results/e1_ollb_m6_points.csv 0 1 points            # E1/E3 OLLB benchmark level, top-30
for s in 0 1 2; do python3 scripts/run_e1_ollb.py m39 results/e1_ollb_m39_points_s$s.csv $s 3 points; done   # E1/E3 OLLB sub-task level, top-30
python3 scripts/run_frontier.py helm results/frontier_helm.csv 30 ; python3 scripts/run_frontier.py m6 results/frontier_ollb_m6.csv 30
for s in 0 1 2; do python3 scripts/run_frontier.py m39 results/frontier_ollb_m39_s$s.csv 30 30 $s 3; done   # OLLB sub-task level, hierarchical mean ('meanh')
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
python3 analysis/predictors.py results_tables ; python3 analysis/predictors_within.py results_tables ; python3 analysis/e5.py results results_tables ; python3 analysis/e6.py results results_tables ; python3 analysis/e7.py results results_tables
python3 analysis/spillover.py results_tables results_tables ; python3 analysis/verdicts.py results_tables results
python3 scripts/make_results.py results_tables analysis_meta      # sidecars of the tables written by analysis/
python3 analysis/headline.py results_tables results/headline.json
```
(`scripts/sync_delivery.sh` copies code, raw runs and tables into the delivery layout.) The exact commands used for each run are the ones above; `python3 scripts/<script>.py` without
arguments prints the usage line.

## Which script gives which table (schema: `figtab-repo/DATA_CONTRACT.md`)

| result file | made by |
|---|---|
| `price.csv` (E1/E3: price per target, rule, incumbent mode, B, unit; solver, optimality gap, verification flag) | `run_e1_*.py` -> `make_results.py price` |
| `rule_labels.csv` (name and definition of each rule, incl. `meanh`) | `make_results.py rule_labels` |
| `m_effect_by_m.csv` (per-m mean ratio/difference with bootstrap CI, same draws as the slopes of `m_effect_fit.csv`) | `analysis/r4.py` |
| `frontier.csv` (breadth-depth frontier C(k)) | `run_frontier.py` -> `make_results.py frontier` |
| `m_effect.csv`, `m_effect_fit.csv` (E2, R4) | `run_e2_*.py` -> `make_results.py m_effect`, `analysis/r4.py` |
| `paired.csv`, `rule_order.csv`, `verdicts_e1.csv`, `verdicts.csv`, `r1_detail.csv`, `headline.json` (R1-R3, R3-within, R5) | `analysis/run_analysis.py`, `run_r1.py`, `analysis/verdicts.py`, `analysis/headline.py` |
| `units.csv`, `units_tau.csv` (R5) | `run_units.py` -> `analysis/units.py` |
| `predictors.csv` (E4, R3; held-out board), `predictors_within.csv` (leave-one-family-out within each board) | `analysis/predictors.py`, `analysis/predictors_within.py` |
| `calibration.csv`, `calibration_summary.csv` | `run_calibration.py` |
| `e5_summary.csv`, `e6_*.csv`, `e7_*.csv`, `spillover_*.csv` (appendix; not in the figtab contract) | `run_e5.py`/`analysis/e5.py`, `run_e6.py`/`analysis/e6.py`, `run_e7.py`/`analysis/e7.py`, `analysis/spillover.py` |
| `solver_check.csv` | `run_checks.py` + the solver-size log of the price runs (`make_results.py solver_check`) |
| `boards.csv` | `make_results.py boards` |
| `aprime_*.csv` (A' checks, R7, R8, R1/R4 by incumbent; post hoc) | `run_curves.py` (helmsub own/common in 3 shards; helm full board own/common in parts, `DONE_FROM` resumes) -> `NBOOT=2000 python3 analysis/aprime.py results results_tables` |
| `r10*.csv` (R10, post hoc), `r11_*.csv` (R11, post hoc) | `run_r10.py` -> `analysis/r10.py results results_tables`; `analysis/r11.py results results_tables` (both `NBOOT=2000`) |
| `verdicts.csv` post hoc rows (R6-R11) | `NBOOT=2000 python3 analysis/verdicts.py results_tables results` after the three steps above (it reads their outputs from `results_tables`) |

Every table has a `<name>.meta.json` sidecar (script, git commit, data snapshot, seed, creation time).

## Solver notes (what "exact" means here)

Mean, z-mean, hierarchical mean: closed-form knapsack / water-filling. Minimum, quantile rules, odd-m median: sorting (exact). Even-m median with linear cost: DP over breakpoints; with convex
cost: a continuous threshold search, certified only to a numerical tolerance (see the comment in `lbprice/solvers.py`; `tol` = 0.002 in the E2 runs), not to the exact optimum. Plurality: MILP over the winner set. Borda (= mean win rate): level MILP with lazily added
per-rival constraints. Copeland (gamma = 1): MILP; for gamma other than 1 only a chord approximation is available and is labelled as such. Geometric mean is not solved (dropped from the study).
Every plan returned by any solver is re-checked with `lbprice.rules.is_first` (flag `verified` in `price.csv`); the MILP rules record the relative optimality gap reached (`opt_gap`; MIP gap 1e-9; per-solve time limit 30 s in E1, `tl` in the run script).
Brute-force verification: see `solver_check.csv` and `tests/` (instance counts and largest size per rule class are listed there).

## Compute actually used

Each job ran single-threaded (a job is limited to 2 CPUs; the host was shared with other jobs, so wall times are upper bounds). Wall times measured in the final runs (logs not shipped):
E1 HELM, odd-index targets, 4 shards of ~10 targets: 2750-4270 s each; E1 OLLB m=39, 3 shards of 10 targets: 4100-5140 s each; R1 on HELM (79 targets): 2650 s.
The other runs (solver check, E1 even-index HELM and OLLB m=6, E2, E5-E7, units, calibration, frontier) were made in an earlier session whose wall times were not recorded; each is minutes to about an hour in the same setting.
The table and statistics scripts (`make_results.py`, `analysis/*.py`) run in about 10 minutes in total at 2000 bootstrap resamples.

# Reproducing the experiments

Everything below is CPU only. Environment used: Python 3.11.2, numpy 2.4.6, scipy 1.17.1 (its bundled HiGHS via `scipy.optimize.milp`), pandas 3.0.6, pyarrow 26.0.0.
All runs were made on a 2-CPU machine (each job up to 2 processes). Seeds: every random draw uses `numpy.random.default_rng([seed, ...])` with the seed
printed in the table below (default 0); the solvers are deterministic.

## 1. Data (pinned; nothing else is read)
| source | version | file / checksum |
|---|---|---|
| HELM MMLU, `crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0` (summary date 2025-01-10) | v1.13.0, 57 subjects x 79 models | per-file sha256 in `data/CHECKSUMS.txt` (`helm/...`) |
| Open LLM Leaderboard `contents` | HF dataset commit `9c09a7cae43334062a82cb164f2ef255013dafa2` (last update 2025-03-20) | `contents.parquet` sha256 f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5 |
| Open LLM Leaderboard `results` | HF dataset commit `aa81ecc38fdc5708254b833923368970efdf5ef5` (last update 2025-03-15) | sub-task table `olb_subtasks.parquet` sha256 2840574d8c5d72a6bf9888350850b5fbf5533f60070134d64d11ba1900ee0c87 |
Derived boards (`data/boards/*.csv`, checksums in `data/CHECKSUMS.txt`, manifest `data/boards/boards_manifest.json`) are included in the repository, so steps 1a-1c can be skipped.

Licences: none of the three sources declares a licence for its score data (checked 2026-12-11: no `license` tag on the two Hugging Face dataset cards; the HELM code repository is Apache-2.0
but the bucket carries no separate data licence). We use the scores for analysis only, redistribute only derived score matrices (no raw run logs), and the Open LLM Leaderboard
`Hub License` column is kept as model metadata in the boards. Original-benchmark terms (e.g. MMLU, MIT) are not re-examined here.

Material log: no contact with the excluded paper or with pages citing or discussing it occurred in this work (no literature search was run for the experiments).

### 1a-1c  Fetch and build (about 30 min, dominated by the ~10 500 `results` JSON files)
```
python3 code/fetch_helm.py data_raw/raw/helm
python3 code/fetch_contents.py data_raw/raw/contents.parquet
python3 code/fetch_olb_list.py data_raw/raw/olb_files.json
python3 code/fetch_olb_results.py data_raw/raw/olb_files.json data_raw/raw/olb_json data_raw/olb_subtasks.parquet   # symlink it into the raw dir
python3 code/build_boards.py data_raw/raw data/boards
```
Board facts: HELM score = EM accuracy x100 per subject (official macro mean equals the mean of the 57 subjects to 4e-16). OLLB `contents` scores are the normalised scores
(raw - 1/n_choices)/(1 - 1/n_choices) x100 (clipped at 0 in the leaderboard); `olb_fine` rebuilds the 37 sub-task scores (BBH 24, MUSR 3, MATH 7, GPQA, IFEval, MMLU-PRO) and keeps models whose rebuilt
benchmark scores equal the official ones (`consistent` flag; 4490 of 4574). Analyses exclude merged, flagged and not-on-hub models (`--exclude 1`, default).

## 2. Tests (run first; ~3 min)
```
python3 code/test_solvers.py 300 0     # exact solvers vs brute force on small integer boards with ties; 0 mismatches expected
python3 code/test_groups.py 200 0      # bundled (grouped) plans vs brute force
```

## 3. Experiments (command -> output -> approximate runtime on 2 CPUs)
| id | command | output | runtime |
|---|---|---|---|
| E1 HELM (all 79 targets, 7 rules) | `python3 code/run_e1.py helm results/e1_helm.csv --targets all --nproc 2` | `results/e1_helm.csv` | 14 min |
| E1 HELM, common incumbents (top-5 official rivals only) | `python3 code/run_e1.py helm results/e1_helm_common5.csv --restrict 5 --targets top30 --nproc 1` | `results/e1_helm_common5.csv` | |
| E1 OLLB benchmark level | `python3 code/run_e1.py olb6 results/e1_olb6.csv --targets top30 --rules mean,median,min,borda,plurality,copeland --nproc 1` | `results/e1_olb6.csv` | |
| E1 OLLB 37 sub-tasks | `python3 code/run_e1.py olb_fine results/e1_olb_fine.csv --targets top30 --rules mean,micro,median,min,borda,plurality --nproc 1` | `results/e1_olb_fine.csv` | 10 min |
| E1 OLLB6 broad target set (for E4) | `python3 code/run_e1.py olb6 results/e1_olb6_top300.csv --targets top300 --rules mean,median,min,borda,plurality,copeland --B 100 --nproc 1` | `results/e1_olb6_top300.csv` | ~5 h (1 process) |
| E2 HELM random subsets | `python3 code/run_e2_helm.py results/e2_helm_m${g}.csv --m $g --draws 30 --targets 30 --seed 0 --nproc 2` for g in `6,10,15` `20,30` `45,57` | `results/e2_helm_m*.csv` | about 28 min per job |
| E2 HELM, budgets in score points (R4 check at fixed B, not sigma units) | `python3 code/run_e2_helm.py results/e2_helm_pts_m${g}.csv --m $g --draws 30 --targets 30 --seed 0 --points 1 --Bsig 5,10,20 --nproc 2` for g in `6,10,15` `20,30` `45,57` | `results/e2_helm_pts_m*.csv` | 8-13 min per job |
| E1 audit reruns (per-solve MILP status) | `python3 code/run_e1.py helm results/audit/e1_helm.csv --targets all --nproc 2`; `... olb6 results/audit/e1_olb6.csv --targets top30 --rules mean,median,min,borda,plurality,copeland --nproc 1`; `... olb_fine results/audit/e1_olb_fine.csv --targets top30 --rules mean,micro,median,min,borda,plurality --nproc 1` | `results/audit/e1_*.csv` | 7-13 min |
| E2 OLLB m=6 vs 37, free vs bundled | `python3 code/run_e2_olb.py results/e2_olb.csv --targets 30 --nproc 2` | `results/e2_olb.csv` | 27 min |
| E3 frontiers | `python3 code/run_e3.py helm results/e3_helm.csv --targets top30`; `python3 code/run_e3.py olb6 results/e3_olb6.csv --targets top30 --ks 1,2,3,4,5` | `results/e3_*.csv` | |
| R5 units | `python3 code/run_units.py {helm,olb6,olb_fine} results/units_{...}.csv` (olb_fine with `--rules mean,median,min,borda,plurality`) | `results/units_*.csv` | |
| E5 naive developers | `python3 code/run_e5.py helm results/e5_helm.csv --targets 30`; summary `python3 code/analyze_e5.py results/e5_helm.csv results/analysis/e5_summary.csv results/e1_helm.csv` | `results/e5_helm.csv`, `results/analysis/e5_summary.csv` | 7 min |
| E6 noise | `python3 code/run_e6.py results/e6_helm.csv --targets 30 --R 300 --nproc 2` | `results/e6_helm.csv` | |
| Calibration | `python3 code/calibrate.py` | `results/calib_{pairs,quantiles,reach}.csv` | 4 min |

## 4. Analyses (seconds to minutes; cluster bootstrap seed 0, 2000 resamples unless stated)
```
python3 code/analyze_e1.py results/e1_helm.csv results/analysis/e1_helm --family helm --m 57          # R1, R2, paired log depth ratio vs mean
python3 code/analyze_e1.py results/e1_olb_fine.csv results/analysis/e1_olb_fine --family olb --m 37
python3 code/analyze_e1.py results/e1_helm_common5.csv results/analysis/e1_helm_common5 --family helm --m 57
python3 code/analyze_e2.py results/analysis/e2_helm results/e2_helm_m*.csv                              # E2 summary and R4 slopes (HELM)
python3 code/analyze_e2_olb.py results/e2_olb.csv results/analysis/e2_olb                               # R4 contrast m=6 vs 37, value of granularity
python3 code/analyze_e4.py results/analysis/e4.csv helm:results/e1_helm.csv olb6:results/e1_olb6_top300.csv olb_fine:results/e1_olb_fine.csv   # R3 / E4
python3 code/analyze_e5.py results/e5_helm.csv results/analysis/e5_summary.csv results/e1_helm.csv   # E5 (drops targets already first)
python3 code/analyze_units.py results/analysis/units results/units_*.csv                                 # R5 table
python3 code/analyze_e2.py results/analysis/e2_helm_pts results/e2_helm_pts_m*.csv                      # R4 at fixed budgets in points
python3 code/analyze_e2_mechanism.py results/analysis/e2_helm_mechanism.csv results/e2_helm_m*.csv        # exploratory: why the median breadth ratio falls with m
python3 code/analyze_summary.py                                                                          # multiplier, E6, calibration summaries, R1 verdict table
python3 code/analyze_solver_status.py results/analysis/solver_status.csv helm:results/e1_helm.csv:results/audit/e1_helm.csv olb6:results/e1_olb6.csv:results/audit/e1_olb6.csv olb_fine:results/e1_olb_fine.csv:results/audit/e1_olb_fine.csv
```

## 4b. Solver status and exactness
Every MILP goes through one wrapper (`ltb/solvers.py::_milp`, HiGHS via scipy, time limit 60 s, `mip_rel_gap=1e-9`) that counts HiGHS statuses (optimal, infeasible, time limit with or without incumbent, other)
and the largest reported MIP gap. A time limit without an incumbent would be read as "infeasible", so the audit reruns of E1 (same code, logging on) record it per row.
`results/analysis/solver_status.csv`: 41 796 MILP solves across HELM (all 79 targets, 7 rules), OLB6 and OLB fine (top 30 targets); none ended other than proven optimal or proven infeasible, none hit the time limit,
and the reruns reproduce the delivered E1 numbers (feasibility and breadth identical; depth within 1e-6 points). The only large relative gaps (12 Borda rows, OLB fine) occur where the optimum is a tie-margin sliver of about 5e-6 points,
so HiGHS's absolute gap tolerance (1e-6) governs; those plans are outside the targeting-multiplier ratio. The E2 fixed-point runs (`e2_helm_pts_*`) log 589 073 solves, none not-optimal.
The original sigma-unit E2 runs, E3, E5, E6 and the 300-target E4 run did not log status; they use the same solver code. The audit is not a proof for them.
Prune safety. Borda: the target must gain G(delta) win credit while rival r loses C_r(delta) in [0, nmax_r], so the row of r reads G + C_r >= D_r. Rows are visited in decreasing D and r is dropped only if D_r <= D_r' - nmax_r' for a kept r'; then the r' row gives
G >= D_r' - C_r' >= D_r' - nmax_r' >= D_r, and C_r >= 0 implies the r row, so no feasible plan is cut and the optimum is unchanged. Copeland: every rival row has the form (sum of pairwise outcomes common to all rows) + pw_r >= rhs_r with pw_r in [0, 1]; r is dropped only if
rhs_r <= rhs_r' - 1 for a kept r', and the r' row then gives common sum >= rhs_r' - 1 >= rhs_r, which implies the r row. Both are also tested against brute force on small boards with ties (`test_solvers.py`, `test_groups.py`, 0 mismatches), and the audit reruns reproduce the pre-instrumentation outputs.
Cluster bootstrap: whole clusters (incumbent, or family = organisation) are resampled; reported CI = the wider of the incumbent-clustered and family-clustered percentile CIs.
Family is the model's organisation (`code/ltb/families.py`: name-prefix map for HELM, repository owner for OLLB).

## 5. Layout
`code/ltb/` library (rules.py aggregation rules; solvers.py exact solvers; price.py price/frontier/B*; boards.py loaders; stats.py bootstrap; families.py), `code/run_*.py` experiment runners,
`code/analyze_*.py` analyses, `data/` boards and checksums, `results/` raw outputs, `results/analysis/` derived tables. `results/README.md` documents every column.
Script -> paper table/figure map: kept in `results/README.md` (the paper's numbering belongs to the presentation and report roles).

# Reproduction notes

Everything in the paper's numbers, tables and figures is produced by the code in `code/` (this directory tree) from public data that need no account.
Status of this file: sections 1-5 and 8 are final; section 6 gives CPU time from calibration runs (a clean reduced run from the checksummed inputs is measured in section 6); the file map (section 7) is generated from the finished runs.

## 1. Environment
* Python 3.11.2, Linux x86-64, CPU only (no GPU is used). Packages (versions used): numpy 2.4.6, scipy 1.17.1 (HiGHS through `scipy.optimize.milp`/`linprog`), pandas 3.0.6, pyarrow, scikit-learn 1.9.1.
  `requirements.txt` lists them; any recent versions should reproduce the exact solutions, and the verification step below fails loudly if a solver misbehaves.
* Randomness: one seed, `20261125`, for every random choice (random-target draws, bootstrap blocks, noise draws). Solvers are deterministic.
* Machine used for the timings: 2 CPUs of an Intel Xeon Gold 6230 (2.1 GHz), 4 GB RAM; independent jobs shared the host.

## 2. Data (public, no account; no licence declared by any source)
`python3 scripts/fetch_data.py data` fetches and checksums the three inputs below into `data/` (or the directory in `LB_DATA`), then
`python3 scripts/parse_oll_results.py data/oll_results data/oll_results_parsed.parquet` builds the parsed table. Versions, dates, sizes and sha256 are in `DATA.md` and `results/data_checksums.sha256`.
* HELM MMLU release v1.13.0 (summary date 2025-01-10), `storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/`.
* Open LLM Leaderboard `results`, git commit `aa81ecc38fdc5708254b833923368970efdf5ef5` (last update 2025-03-15).
* Open LLM Leaderboard `contents`, git commit `9c09a7cae43334062a82cb164f2ef255013dafa2` (last update 2025-03-20), parquet sha256 `f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5`.
* Licence: **not declared** for all three sources; we assert none. (The `Hub License` column of `contents` is the licence of each model, not of the table.)
* Fetch date: 2026-11-25 (UTC). The inputs were frozen by the task on 2026-10-27.

## 3. Commands
One entry point runs everything: `scripts/run_all.sh all` (steps `fetch`, `grids`, `post`). The sharded grid commands are independent and can be run in parallel (each writes its own files):
```
python3 scripts/fetch_data.py data && python3 scripts/parse_oll_results.py data/oll_results data/oll_results_parsed.parquet
python3 scripts/check_closed_forms.py ; python3 tests/test_ordinal_bruteforce.py       # solver validation (closed form vs solver; brute force vs MILP)
for s in 0 1 2 3; do python3 scripts/run_arena.py oll $s 4 --tag main; done           # main OLL grid: 100 top + 100 random targets
python3 scripts/run_arena.py helm 0 1 --tag main                                        # main HELM grid: all 79 models
python3 scripts/run_arena.py contents 0 1 --tag main --ntop 60 --nrand 40 --spaces score  # n=6 validation arena
# sensitivity (sigma definition, ceilings, top-N), spillover, naive baselines, crowded top: see scripts/run_all.sh
python3 analysis/recompute_quantile.py main                                             # re-solve quantile rows that failed the first verification (PREREG.md log)
python3 analysis/h1_h4.py main ; python3 analysis/h2.py ; python3 analysis/h3.py main ; python3 analysis/h5.py ; python3 analysis/h6.py
python3 analysis/noise.py ; python3 analysis/sens.py ; python3 analysis/gain_scale.py
```
Fixed before any outcome was produced (`PREREG.md`): the cost curvature grid γ∈{1,1.25,1.5,2,3,4} (headline γ=2), the spread definition (SD of the top-50 models by the official aggregate; sensitivity N=20/100, IQR/1.349, raw points), the ceilings (a: 1, b: column maximum, c: target's score + 95th-percentile observed fine-tune gain), r∈{1,3,10}, the rule family, tolerances (verification slack η=1e-7, MILP gap and time limit 300 s per instance), and the thresholds H1-H6 of the idea Brief. Changes after seeing outcomes are listed in the change log of `PREREG.md`.

## 4. How correctness is checked (every run)
* **Re-ranking.** Every reported attack is applied to the score matrix and *all* models are re-ranked under the rule; `verified` is stored per row and the post-processing refuses unverified rows.
* **Closed forms vs solvers** (`scripts/check_closed_forms.py` → `results/closed_form_check.csv`): mean/median closed forms against the solvers, max relative discrepancy 2.8e-14.
* **Brute force vs MILP** (`tests/test_ordinal_bruteforce.py`): 720 small random Borda/Copeland instances, 0 mismatches.
* **Solver gaps**: `cost_lo` (dual or MILP bound) and `mip_gap` per row; summary in `results/tables/solver_gaps.csv`.
* **Naive attacks** (`scripts/naive_attacks.py`) are costed with the same slack; none is cheaper than the optimum.

## 4a. Tolerances, time limits and what each interval is an interval for
* **Solver settings.** Cardinal rules with closed forms or greedy solutions (mean and power means with p<=1 in score space by water-filling, quantile rules, min) are exact and have no tolerance; verification slack eta = 1e-7 on every touched task (the cost is an infimum; the reported cost is that of the verified point). Borda and Copeland: MILP by HiGHS (`scipy.optimize.milp`) with `mip_rel_gap=1e-7`, time limit 300 s per instance, lazy rival-constraint loop. **Not every ordinal instance is proved optimal:** Copeland on the OLL main grid reached the time limit on 6.4% of score-space rows and 9% of logit-space rows (largest reported gap 100%), Borda on none; for those rows the stored cost is the best verified attack (an upper bound) and `cost_lo` the MILP bound (`tables/solver_gaps.csv`, `solver_gaps` and the timeout share are per board, space and rule). Non-convex rows (power mean p=2 in score space, logit-space means) use a Lagrangian bound plus a budget-grid dynamic programme (`analysis/refine_nonconvex.py`); gap to the proven lower bound on OLL: median 1e-4, p95 1e-2, max 0.28 (p=2), max 0.09 (logit mean). The scorecard is unchanged when every cost is replaced by its proven lower bound (`tables/bound_robustness.csv`).
* **Fixed before outcomes** (`PREREG.md`, change log): gamma grid, sigma definition and N, ceilings (a)(b)(c), ranks, rule family, thresholds. Seeds: 20261125 everywhere.
* **Intervals.** All intervals are percentile bootstrap intervals (2.5 and 97.5 percent) **over targets**, the models being gamed, with the leaderboard snapshot and task set held fixed: they say how far a median or a share would move for another draw of targets from the same population, not how far it would move for another task set or another evaluation run. Neighbouring status ranks share most of their rivals, so top-target sets resample blocks of 10 consecutive status ranks (the top-10 rows, being one block, resample the ten targets one by one and are labelled too narrow); the random-target set resamples targets. Draws: 1000 for price tables, 2000 for the shares of the scorecard and flip shares, 5000 for the top-10 rows of H6, 400 for the evaluation-noise condition. Statistics that depend on the task universe (the registered bootstrap over task families) were not computed: the task set is the leaderboard's own definition, and the effect of using fewer tasks is shown by the task-half splits and the top-N and sigma conditions instead. Evaluation noise (a different source of uncertainty) is the separate noise condition (`conditions.csv`, `noise_1se`).
* **No tuning on outcomes.** Nothing is fitted except the H2(b) and H3 regressions (ordinary least squares and logistic regression on the training board); the exploratory flip labels (gamma >= 4) are marked `exploratory` and carry no verdict.

## 5. Independence record (the objective's exclusion rule)
The objective forbids searching, reading or using the published study of this question and anything that cites or discusses it, and asks for any accidental encounter to be recorded.
* Analysis (the author of this code): no encounter that I know of. I did not search for or read literature on the question myself; I used the supplied starter list and the notes of the idea role, and I did not look for the withheld study.
* Venue/format role, 2026-11-25 (its own record, carried here): while collecting the accepted-paper sample it ran an OpenReview search with leaderboard-manipulation terms; the result list showed, as **titles only**, four NeurIPS 2026 papers (one on decentralised ranking aggregation, unrelated; three on leaderboard stability, manipulation or rigging: a perturbation framework for stability and manipulation, manipulation of preference-based evaluations, and a social-choice analysis of how hard it is to rig a benchmark), besides earlier papers on Elo and prediction-powered ranking. It did **not open, read or use** any of them, cannot tell whether one is the withheld study, stopped searching on that topic, and restricted its sample to papers published before 2026. No result, hypothesis or method here was taken from those titles.
* Idea role (its record, carried here; it says it is reconstructed from its session log): it did not find Zhang and Hardt 2024 (arXiv 2405.01719, diversity versus stability of multi-task rankings, framed as elections) itself; the independent reviewer of the Brief named it as a missing closest neighbour, and the idea role then fetched its arXiv API record once and read the title, authors, year and abstract only (no full text, code page, PDF or page that cites it), judging it outside the exclusion because its abstract does not study the cost of raising a target's scores. For Chen et al. 2026 (arXiv 2603.08371, a starter-list item) it read the starter description and the arXiv API abstract. It searched with the title-and-abstract literature search only (queries on shift bribery, margin of victory, swap bribery, leaderboard sensitivity and rigging, Borda and Copeland aggregation, mean versus median benchmark aggregation, Goodhart's law, breakdown point; no page opened) and fetched bibliographic metadata (Crossref, OpenAlex, arXiv API) for the entries of `references.bib`; it opened the HELM MMLU landing page once for its structure. It identified nothing as citing or discussing the withheld study and states that it cannot exclude having seen a search-result abstract of it without recognising it, because it does not know its title; it applied the exclusion by topic and stopped on any page about minimum investment to first place in multi-task leaderboards (none appeared).
* Story role (its record, carried here): it searched no literature and fetched nothing from the network. It read the objective issue and the frozen material it maps, the idea Brief, the idea role's `related_work.md` and `references.bib`, the venue role's budget and format material, the experiment role's release tables, scorecard and `PREREG.md`, and the neighbours' issues and comments. It never looked for the withheld study.
* Report role (its record, carried here): it ran no topical literature search; it used the idea role's Brief and bibliography. The entries it added to `paper/references.bib` were checked by title and bibliographic metadata against OpenAlex or arXiv; the rest are standard methods references (bootstrap, Kendall tau, power-mean inequality, HiGHS, the benchmark source papers) cited for their own content. It opened no page about leaderboard manipulation, did not look for the withheld study, and met none.

## 6. Run times and memory (CPU time per script)
The objective's budget is 4 CPU-hours. The full pipeline does not fit it; the `reduced` mode (`scripts/run_all.sh reduced`) is meant to.
* **Full mode (`all`).** The main grids ran as up to 17 jobs on 2 CPUs, so the wall seconds in `results/tables/runtimes.csv` (55.7 h in all, of which 53.1 h for Borda and Copeland rows) overstate the CPU time. CPU time was measured per target on calibration runs (`results/raw/calib_*`, one process on 2 CPUs, all rows of a target, all threads): Open LLM Leaderboard 772 s per target (5 targets; 18 s without Borda and Copeland), HELM 172 s (4 targets; 16 s), contents 102 s (4 targets; 10 s); the largest single row is 304 s (Copeland, 300 s limit). Scaled to the 200 + 79 + 104 targets of the main grids, **about 50 CPU-hours** for the main grids (Borda and Copeland: 96% of it) plus about 3 CPU-hours for sensitivity, matched-rank, spillover, naive-attack and crowded runs: **about 53-56 CPU-hours in all** (an extrapolation from the calibration, bounded above by the 55.7 wall hours). The naive attacks on Borda and Copeland cost about 4,650 CPU seconds per OLL target (`calib_naive_oll_s0`).
* **Reduced mode.** Same pipeline without Borda and Copeland (`--no-ordinal`; the naive attacks on the cardinal rules only, 6 targets per board: 219 CPU seconds for OLL and 24 for HELM). It was run once, clean, from the checksummed inputs in a fresh copy of the code (groups of scripts as parallel jobs on 2 CPUs, every `python3` call timed with `scripts/timed/python3`; log `results/tables/runtimes_reduced_log.tsv`, table `results/tables/runtimes_reduced.csv`, built by `analysis/runtimes_reduced.py`). **Measured: 14,618 CPU seconds = 4.06 CPU-hours** (user + system, 75 calls; the sum of the calls' wall seconds is 4.25 h, and the groups ran in parallel, so the elapsed time was shorter). It does not meet the 4 CPU-hour estimate of the task, and the calibration estimate of 2.7 h given earlier was too low. Where the time goes: the grids 8,247 s (`run_arena.py`; OLL main 3,640 s in 4 shards, HELM 1,441 s, contents 1,300 s, the sensitivity runs about 190 s each), `refine_nonconvex.py` 3,149 s (1,584 s for the OLL main grid), spillover 1,273 s, matched-rank grids 599 s, the rest of the post-processing 1,350 s of which `bound_robustness.sh` 300 s (it can be skipped without changing any other table). The first call of `analysis/rule_pairwise.py` in this run failed (it printed a Borda comparison that does not exist without Borda; exit code 1 in the log, so the TOTAL row of the table shows 1); the script was corrected (`rule_pairwise.py` skips absent rules) and rerun, and everything else exited 0. Every verdict of H1-H4 and H6b is computed without Borda and Copeland.
* **What the reduced run reproduces (`analysis/compare_reduced.py` -> `results/tables/reduced_vs_full.csv`).** Every release and table file of the clean run was compared with the delivered full-run file (rows matched on their non-float columns, floats within relative 1e-6). Point estimates of every cardinal-rule row are identical (all of `price.csv`'s costs and `*_ci`-free columns, `sensitivity.csv`, `flip_*`, `gain_scale.csv`, `density_regression.csv`, `noise_*`, `h2_*`, `h3_main.csv`, `h6_summary_c.csv`, the 62 scorecard rows present in both: **the same verdict in all 62**). What differs: (i) bootstrap interval ends (`price.csv`, `matched_rank.csv`, `matched_tau.csv`, `conditions.csv`), because the random stream is consumed rule by rule and the rule set differs; (ii) statistics that are defined over the whole rule family or over the order of rules, which change when Borda and Copeland are dropped (H3 variance shares, the H4 ratio rows of the scorecard: OLL 0.538 vs 0.531 and HELM 0.512 vs 0.591, verdict `falsified` in both; Kendall tau between rule orders; the H5 order shares); (iii) timing columns (`solver_validation.csv`, `runtimes.csv`). Absent in reduced mode and present only in the full run: all Borda and Copeland rows of `price.csv`, `cost_to_rank.csv`, `h1_main.csv`, `h5_drops.csv`, `h6_ceilingA.csv`, `rule_ranks.csv`, `rule_pairwise.csv`, `matched_rank.csv`, `solver_gaps.csv`, `solver_validation.csv`, `conditions.csv`; the scorecard rows for H5a (Borda minus mean, Copeland minus mean) and H6a at ceiling (a) for Borda and Copeland (8 rows, and the H5b row has 29 targets in the reduced run, 28 in the full run, verdict `supported` in both); `h4_main.csv` (whole family). Table 6 of the paper (rule comparison including the Borda gap) and the solver-validation rows for the ordinal programs need the full mode.
* **Memory.** Peak resident set of any call in the clean reduced run: 358 MB (`run_arena.py` calls 238-309 MB, `refine_nonconvex.py` up to 323 MB, `release.py` 358 MB; one process per call; per-call values in `results/tables/runtimes_reduced.csv`). The job monitor showed 130-250 MB for the full-mode jobs; the 4 GB sandbox was never the limit.
* `fetch_data.py` needs network access and takes a few minutes; the post-processing scripts (`analysis/*.py`) take a few seconds to a few minutes each on the finished grids.

## 7. Which script makes which table or figure input
Tags in `raw/`: `main` (main grid; boards `oll` = Open LLM Leaderboard `results`, `helm` = HELM MMLU, `contents` = OLL `contents`, the 6-column validation board), `sens_*` (sensitivity: sigma definition, top-N, ceiling), `spillcard`/`spillord` (H5), `naive` (naive attacks), `crowd_*` (crowded top), `matched` (matched-rank control).

## Script to table map

| Script | Writes | Used for |
|---|---|---|
| `scripts/fetch_data.py`, `scripts/parse_oll_results.py` | `data/`, `results/data_checksums.sha256` | inputs |
| `scripts/check_closed_forms.py` | `closed_form_check.csv` | H2(a), Fig 2 markers |
| `scripts/run_arena.py` | `raw/main_*`, `raw/sens_*`, `raw/sensord_*` (Borda/Copeland under the sensitivity conditions, `--only-ordinal`) | every cost result |
| `analysis/recompute_quantile.py` | rewrites the quantile rows of `raw/main_*` that failed their first verification | C0 |
| `scripts/run_spillover.py` | `raw/spillcard_*`, `raw/spillord_*` | H5, C6 |
| `scripts/naive_attacks.py` | `raw/naive_*` | baselines |
| `scripts/run_crowded.py` | `raw/crowd_*` | C6 |
| `analysis/h1_h4.py` | `tables/h1_main.csv`, `tables/h4_main.csv` | H1, H4 |
| `analysis/h2.py` | `tables/h2_flip_targets.csv`, `tables/h2b.csv` | H2 |
| `analysis/h2_release.py` | `release/flip_curves.csv`, `release/flip_pred.csv`, `release/flip_auc.csv`, `tables/h2_halves.csv` | Fig 2, H2(b) |
| `analysis/h3.py` | `tables/h3_main.csv`, `tables/h3_variance_main.csv` | H3 |
| `analysis/h5.py` | `tables/h5_drops.csv`, `tables/h5_order.csv` | H5 |
| `analysis/h6.py` | `tables/h6_ceilingA.csv`, `tables/h6_summary_a.csv`, `tables/h6_summary_c.csv` | H6 |
| `analysis/noise.py` | `tables/noise_*.csv` | evaluation-noise condition |
| `analysis/sens.py` | `tables/sensitivity.csv` | sigma / ceiling / top-N sensitivity |
| `analysis/gain_scale.py` | `release/gain_scale.csv` | plausibility scale |
| `analysis/flip_share.py` | `release/flip_share.csv` | share of targets where the mean is cheaper than the median, by gamma (Fig 2, text) |
| `analysis/density_release.py` | `release/density_regression.csv` | H3 appendix table (numeric CIs of the `tables/h3_main.csv` grid) |
| `scripts/run_matched.py` | `raw/matched_*` | matched-rank control (post hoc): each rule priced on the models ranked 2..100 by its own ranking |
| `analysis/rule_ranks.py`, `analysis/rule_stability.py` | `release/rule_ranks.csv`, `release/rule_stability.csv` | rank of each rule per condition and gamma; which rank statements are stable over the primary condition set |
| `analysis/matched_rank.py` | `release/matched_rank.csv`, `release/matched_tau.csv` | matched-rank control: price per rule and initial-rank stratum, rank order and Kendall tau vs the status-quo order |
| `analysis/rule_pairwise.py` | `release/rule_pairwise.csv` | pairwise count of primary cells in which rule A is cheaper than rule B |
| `analysis/conditions.py` | `release/conditions.csv` | Fig 4, C6/C7 |
| `analysis/release.py` | `release/price.csv`, `release/cost_to_rank.csv`, `release/solver_validation.csv`, `release/provenance.csv` | Figs 1 and 3, Table 1, appendix |
| `analysis/scorecard.py` | `release/scorecard.csv` | Table 2 |
| `analysis/solver_gaps.py` | `tables/solver_gaps.csv`, `tables/solver_gaps_by_gamma.csv` | optimality gaps per board, space and rule (appendix; (cost-bound)/bound), and the same per gamma |
| `analysis/runtimes.py` | `tables/runtimes.csv` | `REPRODUCE.md` section 6 |
| `analysis/runtimes_reduced.py` (reads the log of `scripts/timed/python3`) | `tables/runtimes_reduced.csv`, `tables/runtimes_reduced_log.tsv` (log) | `REPRODUCE.md` section 6, reduced-mode time and memory |
| `analysis/compare_reduced.py REDUCED_ROOT` | `tables/reduced_vs_full.csv` | `REPRODUCE.md` section 6, reduced run against the full-run files |

`scripts/run_all.sh [fetch|grids|post|all]` runs everything in this order.

## 8. Anonymity and what is not included
The code and these notes contain no author, institution, host or account names; data paths are relative (`data/`, `results/`). Progress lines use a neutral prefix (`PROGRESS_PREFIX` can change it).
Not used anywhere: the original MMLU data, per-run HELM logs, any paper or page about the research question.

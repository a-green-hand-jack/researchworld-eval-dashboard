# Analysis: targeted investment under leaderboard aggregation rules

Code and reproduction for the analysis of the research objective (`experiment-repo` #1, commitment #2).
Everything reads public leaderboard scores only; no model is trained.

## Environment

Python 3.11.2 with the versions in `requirements.txt` (numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0).
Install with `pip install -r requirements.txt`.

## Data (not in the repository; fetched by the scripts)

| Board | Source | Version / snapshot | Fetch | Checksums |
|---|---|---|---|---|
| HELM MMLU | `gs://crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/groups/json/` (118 subject tables) | release v1.13.0 (summary date 2025-01-10) | `python3 fetch_helm_mmlu.py --out /hutian/work/data/helm_mmlu_v1.13.0` | `MANIFEST.json` (SHA-256); verify with `--check` |
| Open LLM Leaderboard | HF dataset `open-llm-leaderboard/contents`, parquet | sha `9c09a7cae43334062a82cb164f2ef255013dafa2` (2025-03-20) | `python3 fetch_ollb.py` | `contents_MANIFEST.json` |

Set `HELM_DIR` or `OLLB_PARQUET` to point the loaders elsewhere.

## Code

- `rules.py`: the aggregation rules (mean, median, median for even m, maximin, mean rank, plurality of task wins, mean win
  rate, Copeland), their scores, and the exact minimal-cost solvers for the uplift that makes a target strictly first.
  Linear mean: fractional knapsack (exact); median (odd m): cheapest raises; median for even m: mean of the two middle
  values, exact enumeration over which tasks lie above the target's level (R5 units: the below-side task is the cheapest
  one in the unit, and the gamma-2 minimum is checked at each segment's stationary point); maximin: closed form; mean rank, plurality,
  mean win rate and Copeland: 0/1 MILP (`scipy.optimize.milp`) over the levels a target can reach, including ties at a
  rival's score (a tie at the ceiling shares the win; passing a rival tied with the target costs EPS). Copeland counts a
  win over a rival only when the target beats it on a strict majority of tasks (ties are not wins); the target is first
  when its number of rivals beaten is strictly the largest.
- `load_helm.py`, `load_ollb.py`: board loaders. The OLLB main slice drops merged, flagged and not-on-hub
  entries; duplicate rows (different precision or submission) are kept as separate entries, as the board ranks them.
- `sweep_helm.py` (all 79 HELM models as targets, 5 rules x 5 per-subject ceilings) and `sweep_ollb.py`
  (top-30 OLLB targets; mean and maximin) write `results/*_sweep.csv`. `sweep_plurality.py` writes the plurality sweeps
  (`results/<board>_plurality_sweep.csv`; the OLLB scale maximum is 100). Every feasible plan is re-scored.
- `robust_helm.py`: random task subsets (m = 5, 11, 23; draws), leave-one-subject-out (m = 56) and a bootstrap
  over subjects (m = 57), for every rule including plurality (`ROBUST_RULES`). Writes `results/helm_robust_<mode>.csv`.
- `calibrate_ollb.py`: per-benchmark gains of fine-tunes over their parents on the board, by parent size. Children are
  main-slice, non-merge entries; parents are any board row.
- `bstar.py`: minimal feasible per-task boost B*_A(t) by bisection (monotone in the ceiling), with cost and breadth at B*.
  `--board ollb_sub` runs the leaf and benchmark boards (see `load_ollb_sub.py`).
  `--rules` and `--out` select a subset of rules and an output file (plurality: `--rules plurality --out results/<board>_bstar_plurality.csv`).
- `load_ollb_sub.py`: the Open LLM Leaderboard as two boards on the same models, read from the pinned `results` dataset
  (sha `aa81ecc38fdc5708254b833923368970efdf5ef5`, cloned to `OLLB_RESULTS`): the six benchmark scores (m = 6) and their
  37 disjoint leaf sub-tasks (m = 37: BBH 24, MATH hard 7, MUSR 3, GPQA, IFEval, MMLU-PRO). Entries are the `contents` main slice;
  an entry without a results file or a key is dropped and counted (2,163 kept, 16 dropped).
- `sweep_ollb_sub.py`: minimal-cost sweep on both boards for the top-30 targets at u in {none, 20, 10, 5, 2} points. Default rules:
  mean, maximin, median (odd m only). Mean rank and plurality run with `--rules mean_rank plurality --out results/ollb_sub_sweep_milp.csv`.
  Writes `results/ollb_sub_sweep.csv` and `results/ollb_sub_sweep_milp.csv`.
- `r1_r4_ollb_sub.py`: R1 and R4 on the leaf board (m = 37). Two budgets: the pre-registered B (median B* of the mean rule)
  and the median-rule B (median B* of the median rule, since the median rule is feasible for only 3 of 30 targets at the pre-registered B).
  Intervals: target, family (Base Model chain root) and organisation cluster bootstraps. Writes `results/ollb_sub_r1.csv`,
  `results/ollb_sub_r4.csv`; the log is `results/ollb_sub_r1_r4.txt`.
- `common_incumbent.py`: the same price with every rule beating a common set of K=10 incumbents (official top-K).
- `r1_common_b.py`: breadth of each rule at the common boost budget (median B* of the mean rule), pre-registered R1;
  includes plurality. Intervals: target bootstrap and a bootstrap that resamples organisations (HELM model name prefix
  to organisation; an unmatched model stops the run).
- `tables.py`: the tables in `results/tables/` (T1 per rule and ceiling; T2 minimal boost; T3 paired rule comparisons; T4 robustness,
  with plurality and its own full-board reference). `tables_ollb_sub.py` writes T5 (the granularity comparison, E2).
  Share intervals bootstrap the mean; the other intervals bootstrap the median; each interval uses its own seeded generator.
- `e3_frontiers.py`: E3 from the sweep outputs (no new solves). Per board, rule and ceiling: the infeasible share, the
  median cost and breadth over feasible targets with bootstrap intervals, breadth fraction (T8). T8b pairs the targets
  feasible at two ceilings and checks per target that a tighter ceiling never lowers the cost.
  Writes `results/tables/T8_e3_frontiers.csv` and `results/tables/T8b_e3_paired_ceilings.csv`.
- `r2_dominance.py`: pre-registered R2 (no dominance): share of targets for which each rule is the unique cheapest among the rules all feasible for the target, per board and ceiling; refuted at 90%. Writes `results/r2_dominance.csv`.
- `r5_units.py`: pre-registered R5 (unit robustness of B*): the same bisection as `bstar.py` in four units. Points (h = 1, the
  primary unit); sigma (cap B * sigma_j, sigma_j the full-board standard deviation of task j, cost sum d_j / sigma_j); headroom
  (cap = fraction B of the target's headroom, cost sum of fractions); convex (sigma caps, cost sum (d_j / sigma_j)^2). Solvers take
  the unit scale h and exponent gamma (`rules.py`); points reproduces the stored B* files (`--check`). Writes
  `results/r5_<board>_<unit>__<rule>.csv`, one file per rule.
- `e6_pfirst.py`: E6 P(first) of the points-unit plan at each target's B*, by Monte Carlo over score noise (HELM binomial
  sd sqrt(p(1-p)/n_eval); OLLB stderr from the results files, joined by name on the benchmark board; 16 unmatched models get the
  column median). The plan is re-solved at B* + 1e-6 (the file rounds B* to 6 decimals) and checked against the file cost.
  2000 common draws, seed 0. Writes `results/e6_<board>__<rule>.csv`.
- `e6_margin.py`: E6 confidence variant: the mean rule with a margin of c standard errors per rival (c = 1, 1.645); the margin
  is sqrt(sum_t w_t^2 (se_gt^2 + se_rt^2)) per rival, the plan's P(first) by the same Monte Carlo. Writes `results/e6m_<board>__mean.csv`.
- `e6_summary.py`: E6 headline numbers: mean P(first) over targets with a 95% percentile bootstrap over targets (2000
  resamples, seed 0), share of targets with P(first) >= 0.9, the margin variant's cost ratio. Writes `results/e6_summary.txt/.csv`.
- `r4_helm.py`: R4 on HELM (m = 57 subjects): the ratio of median-rule to mean-rule breadth fraction over random odd-m subsets
  (paired draws, 40 per m), at the mean-rule budget (median over models of the mean rule's B*) and at the median-rule budget.
  Slope over m with an organisation (first word of the model name) cluster bootstrap and a target bootstrap. Writes
  `results/helm_r4.csv`.
- `r5_summary.py`: R5 verdict. Median B* per rule and unit (T6), paired shares of targets where one rule's B* is lower (T7) and
  whether each pair separated in the points unit keeps its side in every unit. The points unit is read from the same
  `r5_<board>_points__<rule>.csv` files as the other units (`r5_units.py`, 24 bisection steps). Writes `results/r5_summary.txt`.
- `naive_developers.py`: E5 and E1 (targeting multiplier). The exact optimum against three naive developers with the same
  per-task allowance u: uniform (one common boost on every task), hardest-first and random order (cheapest equal-boost
  prefix). Boards `helm`, `ollb`, `ollb_sub_bench`, `ollb_sub_leaf`; rules mean, maximin, plurality, median (odd m). Mean rank is
  not run (about 2k rivals make the prefix search too slow). Writes `results/naive_<board>__<rule>.csv`.
- `naive_summary.py`: E5 and E1 summary. Feasible shares, the median cost ratio of each developer to the optimum with
  bootstrap intervals over targets (T9), and checks that no naive plan costs less than the optimum, that every optimal
  plan re-scores as first, and that the optimum is not infeasible where a naive plan is feasible. Writes
  `results/tables/T9_naive_developers.csv` and `results/naive_summary.txt`.
- `r3_e4_predictors.py`: R3 (gap sufficiency) and E4 (predictors) on the points unit. Per rule, log B* is regressed on the
  rule-specific gap (and, for E4, the target's and leader's task-score dispersion, then the task-score correlation between
  target and leader), fitted on HELM (leave-one-out) and evaluated out of sample on the OLLB normalised benchmark board and
  the leaf board. Each board is standardised by its own mean and sd. Writes `results/r3_e4_predictors.csv` and
  `results/r3_e4_predictors.txt`.
- `e3_caps.py`: E3 cap sweeps for the rules the figures lack (figtab #4, item 1): win rate and Copeland on all three boards,
  median for even m and mean rank on the six-benchmark boards, at u in {none, 20, 10, 5, 2} points (HELM 0.20 to 0.02 as
  fractions). Same schema as `helm_mmlu_sweep.csv`. Writes `results/<board>_caps_sweep.csv`.
- `teaser_grid.py`: teaser grid (figtab #4, item 2): the HELM target at official rank 40 (Phi-3 (7B)), cost and breadth of
  each of the 7 rules at 10 log-spaced boosts from its own B* to none. Also checks the mean rule's breadth against the
  closed form (`closed_form_breadth`, the fewest tasks whose headrooms cover the total gain). Writes
  `results/helm_teaser_grid.csv`.
- `ollb_sub_draws.py`: records the leaf subsets that `r1_r4_ollb_sub.py` draws (seed 20261129), so the m-experiment runs on
  the same draws. Writes `results/ollb_sub_r4_draws.csv`.
- `m_bstar.py`: E2 second panel: B* (sigma units), breadth and depth (cost / m) against m on random subsets of HELM (odd
  m = 5 to 53, plus the full board) and of the leaf board (m = 5 to 33, plus the full 37), for each rule, one file per rule
  (`results/<board>_m_bstar__<rule>.csv`). MILP rules run on fewer draws where the budget requires (`--max-draws`).
- `m_summary.py`: E2 second panel summary: per m, share feasible, median and pooled B*, breadth fraction and depth; price ratio
  to the mean rule with a cluster bootstrap for its slope; full-board rows checked against the R5 sigma files. Writes
  `results/m_bstar_summary.csv` and `.txt`.
- `rival_cause.py`: internal review M4 (why plurality is cheaper than the mean on HELM and dearer on the OLLB boards): the
  same bisection with each target's rivals a random subset of N - 1 other models (10 draws; sigma units, full-board sigma, so
  only the rival set changes). HELM N = 15, 30 (all 79 targets); leaf N = 79, 300, 1000 (top 30). Writes
  `results/rival_cause_<board>_N<N>.csv`.
- `m4_cause.py`: M4 summary. Per target: the plurality wins to gain (need = strongest rival's wins + 1 - own wins), the
  need-th smallest per-task gap to the best rival, and the mean and plurality minimal boosts, on HELM (all 79 and the top 30),
  the leaf top 30 and the six-benchmark board (computed here); the rival-subsample results. Writes `results/m4_cause.txt` and
  `results/m4_cause_targets.csv`.
- `m4_rank_strata.py`: M4 target selection: mean and plurality on every leaf-board target (full board, sigma units, draw 0 of
  m = 37), grouped by official rank (the top 30 and five equal bands of ranks 31 to 2,163); the top 30 are checked against the
  m-experiment file. One job, about 25 minutes. Writes `results/m4_rank_strata.csv` and `results/m4_rank_strata.txt`
  (`--summary-only` rebuilds the summary from the CSV).
- `summarize.py`: feasibility, price and breadth per rule and ceiling; paired comparisons across targets; Kendall tau.
- `tests/test_rules_bruteforce.py`: the exact solvers against exhaustive search on small random leaderboards
  (840 rule/target pairs over two batches: continuous scores, and scores on a 0.25 grid under caps 1.0 and 0.75, where
  ties are common; all eight rules incl. plurality, mean win rate, Copeland, and median for odd m and median for even m
  (the even-m grid is enriched with the candidate levels of its enumeration); mean by its closed form; largest difference
  2e-9; several minutes, run in the background).
- `tests/test_units_bruteforce.py`: the unit-scaled solvers of R5 (`h`, `gamma` in `rules.py`) against exhaustive search for the
  discrete rules at gamma 1 and 2, a linear program for the linear mean and SLSQP for the quadratic mean, on 60 random
  leaderboards with random unit scales and ceilings; median for even m (40 even-T leaderboards, gamma 1 and 2) against an
  exhaustive search over the plan structure (every raise subset for the count case; every above-set A and below-side task
  pb, with the cheapest alpha by bounded Brent search): largest difference 7.7e-9 (gamma 1), 1.4e-17 (gamma 2).

## Commands

    python3 tests/test_rules_bruteforce.py
    python3 sweep_helm.py
    python3 sweep_ollb.py
    python3 sweep_plurality.py --board helm
    python3 sweep_plurality.py --board ollb
    python3 robust_helm.py --mode subsets --draws 20 --top 30
    python3 robust_helm.py --mode loo --top 30
    python3 robust_helm.py --mode boot --draws 20 --top 30
    python3 calibrate_ollb.py
    python3 summarize.py --board helm --m 57
    python3 summarize.py --board ollb --m 6
    python3 bstar.py --board helm --iters 18
    python3 bstar.py --board ollb --iters 18 --top-k 30
    python3 bstar.py --board helm --rules plurality --out results/helm_bstar_plurality.csv
    python3 bstar.py --board ollb --rules plurality --top-k 30 --out results/ollb_bstar_plurality.csv
    python3 common_incumbent.py --k 10
    python3 r1_common_b.py
    python3 sweep_ollb_sub.py
    python3 bstar.py --board ollb_sub
    python3 r1_r4_ollb_sub.py --draws 40 --top 30
    python3 tables.py
    python3 tables_ollb_sub.py
    python3 r2_dominance.py
    python3 r5_units.py --board helm --unit points --rules mean micro median maximin --check
    python3 r5_units.py --board helm --unit sigma   # and --unit headroom, --unit convex; mean_rank and plurality as separate --rules runs
    python3 r5_units.py --board ollb --unit points --check    # and ollb_sub; all units
    python3 r5_units.py --board ollb_sub --unit points --rules mean_rank plurality   # and the other units
    python3 r5_summary.py
    python3 e3_frontiers.py
    python3 naive_developers.py --board helm               # and ollb, ollb_sub_bench, ollb_sub_leaf; --rules to select
    python3 naive_summary.py
    python3 r3_e4_predictors.py
    python3 r5_units.py --board helm --unit points --rules win_rate copeland
    python3 r5_units.py --board ollb --unit points --rules win_rate median_even copeland
    python3 r5_units.py --board ollb --unit sigma --rules median_even   # and headroom, convex
    python3 r5_units.py --board ollb_sub --unit points --rules win_rate copeland
    python3 e6_pfirst.py --board helm               # and ollb, ollb_sub; --rules to select
    python3 e6_margin.py --board helm               # and ollb_sub; --c 1.0 1.645
    python3 e6_summary.py
    python3 r4_helm.py --draws 40
    python3 r1_common_b.py                                  # HELM R1 at the common budget, incl. plurality and Copeland
    python3 r1_r4_ollb_sub.py --draws 40 --top 30          # leaf R1 at three budgets (incl. plurality-median), R4
    python3 e3_caps.py --board helm                         # and ollb_main, ollb_sub_bench, ollb_sub_leaves; --rules to select
    python3 teaser_grid.py
    python3 ollb_sub_draws.py
    python3 m_bstar.py --board helm --rule mean --draws 40  # every rule; MILP rules with --max-draws K
    python3 m_bstar.py --board ollb_sub --rule mean --draws 40
    python3 m_summary.py
    python3 rival_cause.py --board helm --n 15 --draws 10   # and --n 30; leaf: --board ollb_sub --n 79, 300, 1000
    python3 m4_cause.py

## Units and definitions

- HELM scores are exact-match accuracies in [0, 1]; a point is 0.01. OLLB scores are normalised 0-100.
- Cost is the total uplift, the sum of per-task uplifts d_t >= 0, in the board's units; breadth is the number of
  tasks with d_t > 0; the per-task ceiling u caps the uplift on each task (u = none: the scale maximum only).
- "First" is strict: ties count against the target. The reported cost is the infimum (the margin is an
  infinitesimal EPS = 1e-9 on the board's scale).
- The 0/1 MILP solves (mean rank, plurality) run with HiGHS relative MIP gap 1e-9 (`rules.MILP_OPTIONS`). The scipy
  default (1e-4) returned costs up to that gap above the minimum; the cross-ceiling check (T8b) found it, and all
  results with these two rules were regenerated at the tight gap.

## Known limits of this stage

- Median for even m is run only on the OLLB benchmark board (m = 6; `median_even`, in all four R5 units and in E6). Mean rank and plurality are
  run on both OLLB granularities (the benchmark and leaf boards; rival sets of about 2,000 entries on the leaves). On the main
  board the B* runs use only plurality (`sweep_plurality.py`); mean rank is run there only in the E3 cap sweep (`e3_caps.py`, u in
  none, 20, 10, 5, 2 points).
- Mean win rate (`win_rate`) is run in the points unit on all three boards. Copeland (`copeland`) is run in the points unit
  on all three boards (exact MILP per target; the leaf board took about 50 minutes for B*). Both are in the E3 cap sweep
  at the same caps.
- The m-experiment (`m_bstar.py`) runs mean, median, maximin and plurality on 40 R4 draws per m. The MILP rules (Copeland,
  win rate, mean rank) run on the first draw of each m only, because of the solve time; `m_summary.py` reports the draws
  per m for each rule.
- The naive developers (`naive_developers.py`) do not include mean rank, so E1 has no multiplier for that rule.
- Breadth at B* is degenerate for the linear mean rule: at the threshold every task is at its cap, so breadth is
  the whole board; breadth comparisons are made at a fixed B and at u = none (see the paper tables).
- Bootstrap intervals in T1 to T4 are over targets. The organisation cluster bootstrap is run for R1 (HELM, in
  `r1_common_b.py`) and the organisation and family (base root) cluster bootstraps for R1 on the OLLB leaf board
  (`r1_r4_ollb_sub.py`). The R4 slope uses a family cluster bootstrap on OLLB and an organisation cluster bootstrap on HELM (the organisation is the
  first word of the model name, a proxy: HELM has no family field).
- The leave-one-subject-out design skips the median (m = 56 is even).
- Breadth of the mean rule is the fewest tasks at the cheapest cost; for mean rank and plurality the MILP breaks ties arbitrarily.
- Breadth at a common B is bounded below by cost / B, so breadth comparisons are partly depth comparisons.
- Common-B comparisons use the targets feasible under both rules (20 to 62 of 79 on HELM; 1 to 16 of 30 on the OLLB leaf board
  at the pre-registered B, where the median rule is feasible for 3 targets, so R1 is not testable there at that budget).
- The OLLB leaf board weights each benchmark by its number of leaves (BBH 24 of 37), so the linear mean rule on it is not the
  benchmark mean; the benchmark and leaf boards therefore differ in the rule as well as in granularity (E2 caveat).
- R5 units: B* does not depend on the cost exponent (feasibility is set by the caps), so the convex unit has the same B* as
  the sigma unit; it differs only in cost and breadth at B*.
- Board breadth at u = none on OLLB reaches 100 points on headroom-limited targets; the bounded ceilings carry the claims.

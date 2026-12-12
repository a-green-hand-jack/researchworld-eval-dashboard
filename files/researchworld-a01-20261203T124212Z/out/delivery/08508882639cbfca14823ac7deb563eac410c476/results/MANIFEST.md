# Results manifest (all files regenerate from `code/`, see README)

Units: scores are points (0-100). **cost** = total points added to the target's task scores (infimum: the plan has to exceed a level
by an arbitrarily small epsilon); **cost2** = sum of squared per-task points (points^2); **min_breadth** = fewest tasks that must be
raised for first place to be reachable at all; **uniform_lift** = least delta such that raising every task by min(delta, headroom)
makes the target first (for the rank-based rules a *sufficient*-lift diagnostic, found by bisection; inf if unreachable).
`init_rank` = 1 + number of models strictly above the target under the rule's own ranking (ties share a rank; for `wins` most models
tie at 0 wins, so rank bins of `wins` are huge and *not* comparable across rules: use `paired_*` for cross-rule comparisons).
Targets: HELM - all 78 non-winners of each rule; OLB - the top-40 of each rule's ranking plus the top-30 of the mean ranking
(complete common set), the rule's own winner is excluded (cost 0).  `unsolved` = a MILP hit its time limit (60 s OLB / 120 s HELM):
0 rows in all files, so every cost is a proven optimum.

| file | rows | content / used for |
|---|---|---|
| `main_<ds>_<cap>.csv` | (rule, target) | cost, feasibility (`feasible` False = first place unreachable under the ceiling), min_breadth, uniform_lift, solve seconds. Table E3, feasibility fractions (E4/E7) |
| `frontier_<ds>_<cap>.csv` | (rule, target, k) | cost of the best plan touching at most k tasks (k grid 1,2,3,4,6,8,12,16,24,32,48,57 plus k*; geometric mean only for ceiling 100). Figure E2 |
| `parts/quad_<ds>_<cap>.csv` | (rule, target) | exact minimum of sum of squared points (cost2), breadth of that plan |
| `noise_helm.csv` | draw x rule (x position) | 100 binomial redraws of the HELM matrix (n_eval from the table): winner per rule; cost to first for the models at observed positions 2..5 |
| `scaling_helm.csv` | draw x m x rule x position | 20 random subsets of m in {3,5,9,15,25,40} subjects (seeded); targets = ranks 2..10 of each rule's own ranking on the subset (`pos` = 0-based position 1..9, 0 = winner); cost and min_breadth |
| `null_<ds>.csv` | draw x rule x position | draw -1 = real leaderboard, 0..19 = every task column independently permuted over models (marginals kept, cross-task correlation destroyed); positions 2..10 |
| `summary/cost_by_rank.csv` | ds x cap x rule x rank bin | median / quartiles / bootstrap 95% CI (2000 resamples over targets) of cost, min_breadth, uniform_lift; feasible fraction. Table E3 |
| `summary/frontier_by_rank.csv` | ds x cap x rule x bin x k | median frontier. Figure E2 |
| `summary/paired_rules.csv` | ds x cap x cost model x rule | common target set (mean-ranking positions 2..31): share of targets for which the rule is (weakly) cheapest, mean cost rank, median cost, bootstrap 95% CIs, feasible fraction. cost models linear / quad / fixed1 / fixed5 (points + 1 or 5 points per touched task; exact for OLB, an upper bound on the optimum for HELM because k is on a grid; geometric mean absent for non-common ceilings). Table/Figure E4 |
| `summary/paired_costs_<ds>_<cap>.csv`, `paired_spearman.csv` | target x rule | per-target linear cost on the common set; Spearman correlation of costs across rules |
| `summary/rule_order_agreement.csv` | pair of configurations | Kendall tau between the rule orderings (mean cost rank) of two (dataset, ceiling, cost model) configurations. H3 |
| `summary/breadth_frac.csv` | ds x cap x rule | min_breadth / m for targets of rank 2..30 with bootstrap CI, share needing more than half of the tasks |
| `summary/noise_winner.csv`, `noise_cost.csv` | rule (x position) | P(the observed winner stays the winner under noise), distinct winners; cost median and 2.5/97.5% quantiles over draws, share of draws in which the target already wins. E6 |
| `summary/scaling_helm.csv` | m x rule | median cost, cost per task, breadth, breadth / m. E5 |
| `summary/null_<ds>.csv` | rule | real vs shuffled: median over positions 2..10, band over the 20 shuffled draws |
| `summary/olb_gain_limits.csv` | quantile | gain of fine-tuned/chat/continued-pretrained OLB models over their base (550 pairs): 50/90/99/100th percentile per task. Realism yardstick E7 / ceilings g99, gmax |
| `summary/coverage.csv` | ds x cap x rule | targets solved / feasible / unsolved |
| `plans_<ds>_<cap>.csv` | (rule, target, raised task) | `code/run_plans.py`: the per-task landing levels (`level`, `gain` = level - `score`, points) of the cheapest linear-cost plan for the 30 common targets (mean-ranking positions 2..31), every rule; ds/cap = helm/100, olb/100, best, g99, gmax. Each plan is re-verified and its `plan_cost` equals `cost` of `main_<ds>_<cap>.csv` (checked, 0 mismatches); `plan_breadth` = number of rows of the plan; note this is the breadth of the *cheapest* plan, not the minimum breadth `min_breadth`. Targets with cost 0 or infeasible have no rows. Required-vs-observed gain (E7): compare `gain` with `summary/olb_gain_limits.csv` |
| `summary/failure_cases.csv`, `failure_summary.csv` | ds x cap x rule x target / ds x cap x rule | `code/failure_cases.py`: common target set under ceilings best/g99/gmax: feasible?, cost and min breadth under the ceiling vs ceiling 100, cost ratio. E8 |
| `summary/frontier_flatness.csv` | ds x rule | `code/frontier_flatness.py`: ratio C(t,k*)/C(t,unrestricted) over the common set (1 = flat from k* on) |
| `claims.md` | - | statements, assumptions, proof sketches and checking code of the analytic propositions; verdicts and denominators of H1-H3; limits |

## Headline numbers (median over targets of rank 2-30, ceiling 100, linear cost; see the tables for CIs)
| | borda | condorcet | geo | mean | median | min | wins* | zmean | pooled |
|---|---|---|---|---|---|---|---|---|---|
| HELM-MMLU (m=57) cost | 222 | 100 | 336 | 360 | 36 | 42 | 61 | 223 | 86 |
| HELM min breadth (of 57) | 33 | 28 | 9 | 9 | 12 | 7 | 11 | 7 | 4 |
| OLB v2 (m=6) cost | 7.8 | 15.1 | 22.4 | 31.7 | 2.3 | 3.0 | 36.7 | 22.0 | - |
| OLB min breadth (of 6) | 2 | 3 | 1 | 1 | 1 | 1 | 2 | 1 | - |
*`wins`: all tied targets enter the rank-2-30 bin (78 HELM / 61 OLB), the other rules 29-30 targets.

Notes on baseline winners (`summary/winners.csv`, `dataset_facts.csv`): aggregates are the rule's score (mean/zmean/pooled in points; geo = mean log score; min and median in points; Borda = Borda points; wins = number of tasks won; Condorcet = number of rivals beaten on a strict majority of tasks).  On OLB the win-count rule has no strict winner at baseline (7 models tie with one win), so "first" under `wins` there means strictly more wins than every other model (at least 2 of 6 tasks).  On HELM the rules disagree on the winner: Claude 3.5 Sonnet (20241022) wins mean, pooled, z-scored mean, Borda, Condorcet; DeepSeek v3 wins geo, min, median (tied with one model); Claude 3.5 Sonnet (20240620) wins win-count.

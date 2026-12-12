# Claims the paper may carry: statement, assumptions, proof sketch, the code that checks it

Notation and definitions: `docs/propositions.md`.  S in R^{n x m} (points 0-100), target t, ceiling c_j on task j, headroom h_j = c_j - s_tj,
plan D >= 0 with D_j <= h_j, cost = sum_j D_j (points; every cost is an infimum because "first" is strict), breadth = |supp D|.
Rival r != t is fixed (no other model changes, no spillover between tasks: *assumption A0*, a limitation, not tested).
`min_breadth` = k*_f(t) = least number of raised tasks for which first place is reachable at all.

## Settings of the paper's main result (declared)
* Rule set: mean (macro, equal weights), z-scored mean (`zmean`: w_j ~ 1/sd_j), geometric mean (`geo`, scores floored at 0.1), `min`, lower `median`,
  Borda, win count (`wins`, co-winners all count), Condorcet (first iff strictly more than m/2 tasks above *every* rival).  HELM also has the
  question-count-weighted mean (`pooled`).  Dropped from the plan: trimmed mean, harmonic mean (min and geo bracket them).
* Main setting: ceiling 100 on every task, linear cost (points), targets = the 30 models at positions 2..31 of the mean ranking
  (the *common target set*, `summary/paired_costs_<ds>_100.csv`; the same models for every rule; a rule whose own winner is in the set has cost 0 for it).
  Per-rule rank bins (`summary/cost_by_rank.csv`, `breadth_frac.csv`) use the rule's own ranking and are *not* comparable across rules
  (for `wins` most models tie at 0 wins, so its bin holds 61-78 targets).  Cross-rule claims use the common set only.
* Sensitivity settings: ceiling `best` (HELM, OLB), `g99`/`gmax` (OLB only, realism ceilings from 550 fine-tune/base pairs), cost models linear/quad/fixed1/fixed5, HELM score noise,
  random task subsets (scaling), independence null.  The main setting was fixed as the one that needs no external yardstick (ceiling 100);
  the realism ceilings are the sensitivity, not a second main result.

## Analytic propositions (exact; each is also computed by the solver named, and all solver outputs are re-verified by recomputing the leaderboard)

**P1 mean.**  Let w >= 0 sum to 1, F = Sw, g = max_{r != t} F_r - F_t.  If g <= 0 the cost is 0.  Otherwise the minimum cost is
the fractional-knapsack optimum  min sum D_j s.t. sum w_j D_j >= g, D_j <= h_j: fill tasks in decreasing weight; infeasible iff sum_j w_j h_j < g.
*Corollary:* with equal weights the cost equals m*g whenever feasible, wherever the points are placed; the minimum breadth is
min{k : sum of the k largest h_j >= m g}.  For the z-scored mean and pooled mean the cheapest task is the one with the largest weight.
*Proof sketch:* the objective and the constraint are linear in D (LP); the greedy rule is optimal for a fractional knapsack with a single
covering constraint.  *Checked by:* `tests.py` (closed form vs a dense LP and vs the cardinality-constrained MILP, 0 mismatches) and by verification of every sweep plan.

**P2 median (lower median = order statistic ceil(m/2)).**  theta = max_{r != t} med_r.  t is first iff at least floor(m/2)+1 of its scores
are strictly above theta.  Hence k* = max(0, floor(m/2)+1 - #{j: s_tj > theta}) (reachable iff enough tasks have c_j >= theta) and the minimum cost is the sum of the
k* smallest gaps (theta - s_tj) among the tasks with s_tj <= theta, c_j >= theta.  Raising a task beyond theta, or raising more than k* tasks,
buys nothing, so the frontier C(t,k) is flat for k >= k*.  *Proof sketch:* the median exceeds theta iff the count of scores above theta
reaches floor(m/2)+1; each such count requires a distinct task to reach theta; the cheapest k* tasks are the smallest gaps.  *Checked by:* `tests.py` (brute force over landing levels).
**Consequence for H1:** the breadth is "half the tasks" only in the worst case (target above theta nowhere); near-top targets already clear theta on many tasks.

**P3 min.**  theta = max_r min_j s_rj.  First iff every s_tj > theta.  k* = #{j: s_tj <= theta}, cost = sum_j (theta - s_tj)_+.  Checked by `tests.py`.

**P4 geometric mean / concave power means.**  Maximising sum_j log max(s_j + D_j, 0.1) for a given cost is water-filling: raise the lowest scores to a common level L
(clipped at the ceilings); the cost is found by bisection on L.  With a common ceiling the best k tasks are the k lowest scores (exchange argument), so
C_geo(t,k) is exact for ceiling 100 (the sweep reports geo frontiers for ceiling 100 only).  *Checked by:* `tests.py` (SLSQP, exhaustive subsets, 0 mismatches).  The same structure gives P4' for squared cost (below).

**P5 rank-based rules (Borda, win count, Condorcet).**  On each task the plan lands on the score of some rival (any other landing level is dominated: a higher one costs more and beats nobody
new, a lower one beats nobody new), so the problem is a multiple-choice 0-1 program over (task, rival level); solved exactly by HiGHS (all runs proven optimal: `summary/coverage.csv`, `unsolved` = 0 everywhere).
Condorcet lower bound: k* >= max_r (floor(m/2)+1 - #{j: s_tj > s_rj}).  *Checked by:* `tests.py` (brute force over all landing levels, ties and per-task ceilings, `python tests.py 150`: 1650 checks, 0 mismatches).

**P6 convex (squared) cost.**  mean: D_j = clip(lambda w_j / 2, 0, h_j) (KKT water-filling); geo: D_j (s_j + D_j) = lambda/2 clipped; min/median: same landing levels as linear;
Borda/wins/Condorcet: the P5 program with squared level costs.  *Checked by:* `tests_quad.py 150` (750 order-based brute-force checks, 109 mean and 55 geo SLSQP checks, 0 mismatches).

**Not proven (level of results, not theorems):** monotonicity of every rule in the target's own scores is used for the feasibility test (a target can be first iff it is first with every task at its ceiling);
it is immediate for the score-based rules and Borda/wins/Condorcet.  The cost of the k-restricted problem for the rank-based rules is a MILP optimum, no closed form.

## Empirical claims (H1-H3) and their verdicts (denominator: the 30 common targets unless stated; CIs = bootstrap over targets, 2000 resamples)

* **H1 (breadth), as stated in the Brief: partly refuted.**  Only Condorcet (and Borda on HELM) needs about half of the tasks on HELM (breadth/m 0.49 and 0.58, `summary/breadth_frac.csv`, rank 2-30 bins);
  on OLB (m=6) Condorcet needs 3 tasks (0.50), Borda 2.  Median needs 12 of 57 (0.21) on HELM and 1 of 6 on OLB; mean-type rules need 1-9 tasks (their obstacle is cost, not breadth).  Breadth/m for the median falls with m (`summary/scaling_helm.csv`).
* **Frontier shape (breadth is a threshold, depth is flat?).**  Exactly flat from k* on: equal-weight mean (P1), median and min (P2, P3), and on OLB also win count and z-scored mean.  Approximately flat: HELM geo (median C(k*)/C(unrestricted) 1.05, max 1.09), win count (1.04, max 1.41), Condorcet (1.07, max 2.7), z-scored mean (1.14).  **Not flat:** HELM Borda (median 1.54, 75th percentile 1.85, max 22) and, on OLB, Condorcet (median 1.23, max 3.0), geo (1.22, max 1.5): `summary/frontier_flatness.csv` (`code/frontier_flatness.py`).  A statement "once reachable the cost is flat" is therefore a theorem for mean/median/min only; for the others say "nearly flat" with these ratios or restrict it.  The median-over-targets frontier curves in a figure are also affected by *selection* (a target enters the curve at its own k*), so they are not per-target flatness evidence.
* **H2 (depth: the cheapest rule depends on the target and the data set): supported.**  Share of the 30 common targets for which the rule is (weakly) the cheapest, ceiling 100, linear cost
  (`summary/paired_rules.csv`, with CIs): HELM wins 0.57, min 0.27, median 0.20 (shares overlap because of ties; the three cost 28-36 points at the median target) vs mean/zmean/borda 0 (380 / 238 / 231 points);
  OLB median 0.63 (2.9 points), Borda 0.23 (8.0), min 0.13 (9.7); mean 31.8, geo 22.2, zmean 23.2, wins 16.8, Condorcet 15.3.  No rule is cheapest everywhere.
  Costs of rules are strongly rank-correlated across targets on HELM and decoupled on OLB (`summary/paired_spearman.csv`).
* **H3 (robustness): mixed.**  Within a data set the rule ordering is stable across ceilings and cost models (Kendall tau between the rule orderings of two configurations, `summary/rule_order_agreement.csv`: median 0.98 for the same cost model, 0.79 across cost models); across the two data sets it is not
  (tau medians 0.24-0.29 over the configuration pairs, range -0.14..0.43): which rule is cheapest is a property of the leaderboard.  Noise (HELM): the observed winner stays the winner in 26-64% of binomial redraws (pooled 86%): `summary/noise_winner.csv`.
* **Noise caveat.**  "The baseline winner stays first" (`summary/noise_winner.csv`) is computed with the draw's `argmax` (ties broken by model index).  At baseline the median rule has two co-winners, so its 27% is the probability that *one particular* of the two co-winners is first (a tie at the top occurs in 1 of 100 draws); for the win count 18 of 100 draws have a tie at the top (strict-and-same: 20, argmax-same: 26); for min 3 of 100.  mean, geo: no ties.
* **Realism ceilings (E7/E8).**  On the common set under `g99` first place is unreachable for min in 12/30 targets, Condorcet 4/30, win count 2/30, none for the other rules; under `gmax`: min 4/30, none else; cost inflation
  of the reachable cases is ~1 (median ratio 1.00) except geo (1.16, g99) and z-scored mean (1.58, g99): `summary/failure_summary.csv`, per case `summary/failure_cases.csv`.
  **Denominator warning:** over *all* targets solved (OLB top-40 of each rule's own ranking) win-count is unreachable in 34-50% of targets under g99/gmax (`summary/coverage.csv`); those include
  models far from the top.  Quote the denominator.
* **Null model** (`summary/null_<ds>.csv`; median cost over leaderboard positions 2..10 of each rule, real leaderboard vs 20 draws in which every task column is permuted over models, marginals kept, cross-task correlation destroyed).
  HELM: real cost is higher than the shuffled median for mean (156 vs 73), geo (139 vs 49), Borda (54 vs 5.0), Condorcet (20.6 vs 6.5) and wins (8.2 vs 2.1), about equal for median (3.3 vs 3.7) and lower for min (3.0 vs 5.5).
  OLB: higher for geo (15.8 vs 8.2) and mean (24.6 vs 19.6), equal for wins, lower for Borda (4.6 vs 7.8), Condorcet (11 vs 28), median (1.3 vs 8.8) and min (1.8 vs 3.1).  So cross-task structure of real leaderboards matters, in both directions; the shuffled band (2.5-97.5% over 20 draws) is in the file.
* **Not tested / limits:** spillover (assumed away), noise on OLB (no per-task n_eval in the leaderboard table), trimmed/harmonic rules, only two leaderboards, targets limited to the top 30-40 models of each ranking; HELM frontiers use a k grid, so fixed-cost-per-task results there are upper bounds on the optimum.

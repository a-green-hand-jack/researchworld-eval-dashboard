# Setting, definitions and exact results (source of the paper's Sections 3-4)

**Leaderboard.** S in R^{n x m}: score s_ij of model i on task j (points 0-100, higher is better). Target t. A rule f maps a
leaderboard to a ranking; t is *first* iff its aggregate is strictly larger than every other model's.

**Targeted investment.** A plan is a vector D >= 0 with s'_tj = s_tj + D_j <= c_j (ceiling c_j: 100, the best score observed
on task j, or s_tj + an observed fine-tuning gain limit). Nothing else changes: no spillover to other tasks, other models fixed.
*Depth/cost* C(D) = sum_j D_j (points); *breadth* |supp D|.  Because "strictly larger" has no minimum on a continuum, all
costs are infima (the plan has to exceed a level by an arbitrarily small epsilon; `core.apply_plan` adds 1e-7 and every
reported plan is re-verified on the recomputed leaderboard).
Frontier: C_f(t,k) = inf cost with at most k raised tasks; k*_f(t) = least k with C_f(t,k) < inf ("minimum breadth");
uniform lift delta_f(t) = least delta such that raising *every* task by min(delta, headroom) makes t first.
All rules below are monotone in the target's own scores (raising never hurts), so t can be made first iff it is first when
every task is at its ceiling (feasibility test used in the code).

**Rules.** Let rival aggregates be fixed (score-based rules) or recomputed (rank-based rules).
* mean(w): F_i = sum_j w_j s_ij, sum w = 1.  w = 1/m (macro), w_j proportional to #questions (HELM "pooled"/micro), w_j proportional to 1/sd_j (z-scored).
* geo: mean_j log max(s_ij, 0.1).  min: min_j s_ij.  median: lower median (order statistic ceil(m/2)).
* borda: sum_j (#models with lower score + 1/2 #other models tied).  wins: number of tasks on which a model has the highest score (co-winners all count).  condorcet: t is first iff it beats every rival on a strict majority of tasks (> m/2).

**P1 (mean).** Let g = max_{r != t} F_r - F_t > 0, h_j = c_j - s_tj.  min cost = the optimum of the fractional knapsack
"sum_j w_j D_j >= g, 0 <= D_j <= h_j": fill tasks in decreasing w_j.  With equal weights the cost is m*g wherever the points are put
(cost independent of how the investment is spread), and k* = min{k : sum of the k largest h_j >= m g}.  So the mean rule never
forces breadth unless a single task's headroom is below m*g; a weighted mean makes the highest-weight task the cheapest place to invest (pooled: the task with most questions; z-scored: the task with the smallest spread).
*Tested:* `tests.py` (LP + MILP cross-check, 0 mismatches).

**P2 (median).** theta = max_{r != t} med_r.  t is first iff more than ceil... precisely: at least floor(m/2)+1 of its tasks lie strictly above theta.  Hence k* = max(0, floor(m/2)+1 - #{j : s_tj > theta}) (if ceilings allow) and the min cost is the sum of the k* smallest values (theta - s_tj)_+ ; investing more than theta on a task, or on more than k* tasks, buys nothing: the frontier is a step.  Any plan needs >= floor(m/2)+1 - #{j: s_tj > theta} raised tasks, which is the whole story for a target already above the rival median on most tasks.
**P3 (min).**  k* = #{j : s_tj <= theta_min}, theta_min = max_r min_j s_rj; cost = sum (theta_min - s_tj)_+.
**P4 (geo; concave power means p<1).** maximising sum log s'_j for a given cost is water-filling: raise the lowest scores to a common level L (within ceilings): cost via bisection on L.  With a common ceiling the best k tasks are the k lowest scores (exchange argument; checked by exhaustive search in `tests.py`).
**P5 (wins, borda, condorcet).** For each task the plan lands on a score of some rival (any larger level is wasted, any smaller does not change who is beaten), so the problem is a multiple-choice 0-1 program (`core._level_milp`, HiGHS), exact; rivals that can no longer block are dropped.  Condorcet: k* >= max_r (floor(m/2)+1 - #{j: s_tj > s_rj}) .
**Exactness checks.** `tests.py`: brute force over all landing levels on random small leaderboards with ties and per-task ceilings (`python tests.py 150`: 1650 checks, 0 mismatches), LP for the mean, SLSQP and exhaustive subsets for geo.

**Cost models (robustness, `run_quad.py`, `analyze.py`).**  *Quadratic*: cost = sum_j D_j^2 (a convex per-task cost). Exact: mean - KKT water-filling D_j = clip(lambda w_j/2, 0, h_j); geometric mean - D_j(s_j+D_j) = lambda/2 clipped (valid because every target score is >= the 0.1 floor, checked); min, median - same landing levels as for linear cost; borda / wins / condorcet - the level MILP with squared level costs (rival scores remain the only useful landing levels). Cross-checked in `tests_quad.py` (750 brute-force checks of the order-based rules, 109 mean-vs-SLSQP, 55 geo-vs-SLSQP, 0 mismatches). *Fixed + linear*: cost = points + f per touched task = min_k C_f(t,k) + f k from the frontier (exact for OLB, m=6; upper bound for HELM where k is on a grid).
**Level of results (what the sweep shows, not proofs).**  (i) Mean rules: cost = m x (gap in the mean) irrespective of where the points go; the cost grows linearly in m (HELM subsets: ~2.7-2.9 points per task for m=3..40) while the breadth needed stays at 1-3 tasks. (ii) median / min / wins: cost stays small and does not grow with m (median 3.2 -> 4.0, min 6.3 -> 6.2, wins 22 -> 6.8 points from m=3 to 40), breadth/m falls with m. (iii) borda / condorcet: breadth ~ 1/3-1/2 of m, cost growing with m.

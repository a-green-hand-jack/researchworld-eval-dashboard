# Closed forms, flip condition and MILP formulations actually implemented

Everything below is what `src/solvers.py`, `src/ordinal.py`, `src/theory.py` and `src/spillover.py` implement; each item says how it was checked.
Notation: score matrix S (M models x n tasks), target t, s = S[t], rivals fixed, ceilings u_j >= s_j, spread sigma_j > 0, cost of investment
delta_j >= 0 on task j in score space C(delta) = sum_j (delta_j / sigma_j)^gamma, gamma >= 1 (logit space: delta replaced by the change of
l(clip(x, eps, 1-eps)), sigma by sigma^l). I*_r(t; A) = inf C over x = s + delta <= u such that t is in the top r under A, **ties against t**;
the infimum is not attained when the winning condition is strict, so every returned solution is checked after adding a slack eta = 1e-7 to each lifted
task (`solvers.verify`: full re-ranking over all M models with the aggregate recomputed from the whole matrix).

## 1. (Weighted) mean — `solve_mean`
A(x) = w.x with w >= 0, sum w = 1 (OLL official rule: w from the benchmark's normalised weights; unweighted: w = 1/n).
Let m be the r-th largest rival aggregate and G = m - w.s (G <= 0 => cost 0). Minimise sum (delta_j/sigma_j)^gamma s.t. w.delta >= G, 0 <= delta <= u - s.
* gamma > 1, ceilings not binding: Lagrangian => delta_j proportional to (w_j sigma_j^gamma)^(1/(gamma-1)) and, by Hölder,
  **I* = G^gamma / (sum_j (w_j sigma_j)^g')^(gamma-1)**, g' = gamma/(gamma-1); equivalently I*^(1/gamma) = G / ||w sigma||_{g'}.
* gamma = 1: fractional knapsack, I* = G / max_j w_j sigma_j until the ceiling of that task is hit, then the next task.
* With ceilings: water-filling, delta_j = min(u_j - s_j, (lambda w_j sigma_j^gamma / gamma)^(1/(gamma-1))), lambda by bisection (exact: convex, KKT).
* gamma -> infinity: I*^(1/gamma) -> G / sum_j w_j sigma_j.
Check: `scripts/check_closed_forms.py`: closed form vs solver on the 5,738 instances where no ceiling binds (1,616 mean, 4,122 median; OLL and HELM, r in {1,3,10}, gamma in {1,1.25,1.5,2,3,4}).
5,410 of them (1,448 mean, 3,962 median) have a positive closed-form cost, where the relative discrepancy is defined: max 2.8e-14 (`results/closed_form_check.csv`);
the other 328 are targets already first under the rule (cost 0; solver cost <= 9e-11).

## 2. k-th-largest rules (median k = ceil((n+1)/2); max k = 1; min k = n; q_top k = ceil(n/4); q_low k = ceil(3n/4)) — `solve_quantile`
A(x) = k-th largest coordinate. With m the r-th largest rival value of A, t is in the top r iff x_j > m on at least k tasks. Cost is separable and
increasing, so the cheapest way is to lift the k cheapest tasks to just above m: **I* = sum of the k smallest ((m - s_j)^+/sigma_j)^gamma** (tasks above m cost 0;
tasks with u_j <= m cost infinity). Check: same file, 4,122 non-binding median instances (3,962 with positive cost, max relative discrepancy 0 to machine precision); independent brute force (`tests/test_ordinal_bruteforce.py`).
Min rule: k = n, all tasks must exceed m (I* = sum_j ((m - s_j)^+/sigma_j)^gamma, infeasible if any u_j <= m).

## 3. Mean vs median and the flip — `theory.flip_profile`
For the unweighted rules with ceilings not binding: I*_mean^(1/gamma) = G / ||w sigma||_{g'} and I*_med^(1/gamma) = ||z_(1..k)||_gamma where z_j = (m_q - s_j)^+/sigma_j and
z_(1..k) are its k smallest entries. Limits: gamma = 1: G / max_j w_j sigma_j vs sum of the k smallest z; gamma -> infinity: G / sum_j w_j sigma_j vs z_(k) (the k-th smallest).
The sign of log(I*_mean / I*_med) as a function of gamma can change (the flip). We count sign changes on a grid gamma in {1,...,40} with the exact solvers
(`analysis/h2.py`): on the registered range gamma in [1,4] the median is cheaper in 100% of OLL targets and 98.7%-100% of HELM targets; the mean is cheaper only for gamma >= 6.
We have not proved how many crossings are possible; the paper may only state that the sign can change and report the measured crossing locations.

## 4. Power means p <= 1, p != 1 (geometric mean p = 0, p = -1), p = 0.5, p = 2 — `solve_pm_convex`, `solve_separable_dp`
For p <= 1 the constraint sum g_p(x_j) >= T (g_p = x^p, log, or -x^p) is concave, the cost convex: exact by a Lagrangian with nested bisection.
p = 2 (convex g, non-convex problem) and logit-space costs use `solve_lagrangian`: per-task cost-value hull on a fine grid, a dual lower bound and a feasible
primal; the relative gap is stored (`cost_lo`, `mip_gap`; <= 1e-4 on the main grid, see `results/tables/solver_gaps.csv`).

## 5. Borda (mean rank) and Copeland — `src/ordinal.py`
Borda points of t on task j are piecewise constant in x_j with jumps at rival scores, so only "levels" matter: task j is left alone or lifted to just above one of the rival scores
v in [s_j, u_j) (cost c_j(v)); one binary per (task, level), one level per task. Constraints for rival i: t's points exceed i's points (r = 1), or, for r > 1, with a big-M indicator z_i
"rival i stays above t" and sum_i z_i <= r - 1. Copeland: per pair (t, i) the number of tasks t wins is a function of the chosen levels; t beats i iff it wins more than half (ties 1/2),
Copeland score = number of rivals beaten (ties 1/2); the pairwise rows use b/w indicator variables. Rivals are handled lazily: start with the closest rivals, solve, re-rank the full
solution over all M models, add violated rivals, repeat (the final solution is verified over all M by construction; the objective bound is valid for the final subset, hence a lower bound
for the full problem, so the reported optimum equals the full optimum at termination). Check: 720 random small instances against brute force over all level combinations: 0 mismatches, max
abs cost difference 1.3e-5 (tolerances of HiGHS), `tests/test_ordinal_bruteforce.py`. MILP time limit 300 s per instance; the MILP gap is stored per row.
**Lemma B (Borda breadth bound) and Lemma Q (Copeland) are not proved here; no breadth statement about Borda/Copeland is made except as a measurement.**

## 6. Spillover — `src/spillover.py`
Effective scores x = s + B delta (B[k,j] = cov/var of observed fine-tune gains, clipped to [0,1], diagonal 1; scaled lam*B + (1-lam)*I, lam in {0.25, 0.5, 1}).
Mean: LP over (delta, epigraph cost, clipped effective score y_k <= min(1, s_k + (B delta)_k)) with tangent cuts on the convex cost, cutting-plane rounds until the relative gap
between the LP value (lower bound) and the exact cost of its delta (feasible) is <= 2e-3. k-th largest: same with binaries z_k ("task k ends above m"). Borda/Copeland: upper bound only
(cheapest delta with B delta >= x* - s for the uncoupled optimum x*), so reported coupled costs are upper bounds. Verification: re-rank over all M with x = s + B delta (+eta).

## 7. What is a lower bound on what
Fixed-rival costs are lower bounds on the cost when rivals respond. Costs are infima. Observed gains (plausibility scale) are survivor-selected observational differences, not causal effects.

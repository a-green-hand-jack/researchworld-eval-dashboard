# Which solvers are exact (answer to experiment-repo#8)

Rules (13): min, harmonic (p = -1), geometric (p = 0), mean, quadratic (p = 2), max, q25, median, q75, Borda, plurality, Condorcet-winner-first, Copeland.
Geometric and harmonic means are shifted by EPS_GEO = 0.01 inside the rule (zeros occur), so they are the means of (score + 0.01).

| rule | breadth (fewest tasks raised to their cap) | depth (least points) | verification |
|---|---|---|---|
| min, q25, median, q75, max | exact, closed form (order statistic) | exact, closed form | brute force (`test_solvers.py` breadth; `test_ext.py` depth) |
| mean | exact: the k largest headrooms (Prop. 2) | exact: gap x m (Prop. 2) | brute force, SLSQP |
| geometric, harmonic | exact: the transformed gain g(c_j) - g(x_j) of raising task j to its cap is separable and additive, so the k largest gains are optimal | exact: concave g, so the problem is convex and water-filling (equal level, clipped at the caps) is the KKT solution | breadth: brute force over task subsets; depth: independent SLSQP solve (`test_ext.py`, never cheaper, within 1e-4) |
| quadratic (p = 2) | exact (same additivity argument, g convex) | **not solved** (`NotImplementedError`; stored as `na`) | breadth: brute force |
| Borda, plurality, Copeland, Condorcet-first | exact: MILP, `mip_rel_gap = 0` | exact: MILP over the per-task breakpoint levels | brute force over the same levels; 4 depth cells hit the 60 s limit and are stored as `limit` (not results) |

So the paper's "13 rules, exact" holds for breadth and for the smallest feasible boost B* only where B* is defined: B* excludes max, quadratic and harmonic (`bstar.py` DROP). **Depth of the quadratic mean has no solver**: depth is exact for 12 rules, breadth for 13. The quadratic mean enters no depth figure, table or hypothesis of the paper (`rtests.py` skips it; `R2RULES` lacks it).

Verification run: `test_solvers.py` 4232 checks (breadth for all 13 rules, depth of the four rank rules), 0 mismatches; `test_ext.py` 5294 checks (depth of the other rules under the point schedule and the others by SLSQP / brute force; the frontier), 0 mismatches. These are random instances of at most 6 models and 5 tasks.

## The one heuristic: the geometric-mean frontier C(k) (Fig. 1, `frontier_*_geo.csv`)

C(k) = least points when at most k tasks may be raised. For the geometric mean, `invest_ext.depth_atmost_k` picks the task set with a MILP over a 40-level grid and polishes it by exact water-filling and swap moves: it returns a valid plan (an upper bound) and is not proved optimal. The other frontier curves are exact (closed form or MILP). Not the geometric breadth or depth of the grids, which are exact (table above), nor the harmonic mean, which has no frontier.

Check (new): `code/geo_frontier_bound.py` computes a certified lower bound with a MILP over the concave log-gain replaced by 300 tangents per task (a relaxation), for all 30 non-trivial points of the frontier files (2 boards x 2 caps x the k at which the frontier is not yet on its plateau). Result, `results/geo_frontier_bound.csv`: all 30 MILPs solved to optimality, the upper bound never below the lower one, and the largest relative gap (upper - lower) / upper is 1.0e-5 on HELM and 2.6e-5 on OLLB-fine (tangent and solver tolerance). The plotted geometric curve is therefore optimal to 0.003 % at every plotted k with k > 0 that is not already on its plateau (on the plateau it equals the exact unconstrained depth). Suggested caption wording: "the geometric mean is solved by a task-set search and verified optimal to 0.003 % by a lower bound."

## The four rules not in the main text: `tables/T11_unreported_rules.csv`

`code/unreported_rules.py` (grids `grid_*_full*.csv`, targets rank 2-31, family-cluster bootstrap with the seed and draws of `rtests.py`), for the caps ('top', 1) and ('rel', 0.1) on the four boards: feasible share, median breadth fraction, breadth minus the mean's, median depth and the paired mean log depth ratio to the mean with 95 % interval.

"""Teaser grid (figtab request, experiment-repo#4, item 2): cost and breadth of the cheapest plan for one HELM target
under each rule, on a log-spaced grid of the per-task boost B from the rule's own B* to none, in the points unit
(cap = min(top, s_gt + B), as in r5_units.py).

The target is the model at official rank 40 on the HELM macro mean (Phi-3 (7B)). Each rule's B* is re-solved here by
the R5 bisection (24 steps), so the first grid point is feasible. The last grid point is B = top - s_g, the scale
maximum on every task (u = none). Breadth is the number of tasks with a boost above 1e-12. For the mean rule the
breadth is also checked against the closed form: with equal task weights every allocation with the cost-optimal total
has the same cost, and the fewest tasks is the least k whose k largest headrooms add up to the total gap (the
tie-break in rules.min_cost_mean).

Writes results/helm_teaser_grid.csv. Run: python3 teaser_grid.py
"""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from load_helm import load  # noqa: E402
from r5_units import bisect, cap_at, solve  # noqa: E402
from rules import verify  # noqa: E402

TARGET_RANK = 40
RULES = ["mean", "median", "maximin", "mean_rank", "plurality", "win_rate", "copeland"]
N_GRID = 10
ITERS = 24
FIELDS = ["rule", "point", "B", "is_none", "bstar", "feasible", "cost", "breadth", "verified", "margin",
          "closed_form_breadth"]


def min_tasks_mean(S, g, cap):
    """Fewest tasks that can carry the mean rule's cost-optimal gain (equal weights): least k with the k largest headrooms
    (cap - s_g, as the rule sees them) summing to the total gain T * (A_rival - A_g + EPS)."""
    from rules import EPS, score_mean
    M, T = S.shape
    A = score_mean(S)
    gap = np.delete(A, g).max() - A[g] + EPS
    if gap <= 0:
        return 0
    head = np.sort(np.maximum(cap - S[g], 0.0))[::-1]
    need = T * gap
    csum = np.cumsum(head)
    return int(np.searchsorted(csum, need - 1e-12) + 1)


def main():
    d = load()
    S, names = d["scores"], d["models"]
    top = 1.0
    official = S.mean(axis=1)
    order = np.argsort(-official)
    g = int(order[TARGET_RANK - 1])
    assert names[g] == "Phi-3 (7B)", names[g]
    h = np.ones(S.shape[1])
    n = d["n_eval"]
    bmax = float(np.max(top - S[g]))  # the largest boost any task can take (the none end of the grid)
    out = os.path.join(HERE, "results", "helm_teaser_grid.csv")
    with open(out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS)
        wr.writeheader()
        for rule in RULES:
            B0, _ = bisect(rule, S, g, top, h, 1, n, ITERS)
            assert B0 is not None and B0 > 0, (rule, B0)
            grid = B0 * (bmax / B0) ** (np.arange(N_GRID) / (N_GRID - 1))
            grid[-1] = bmax  # exact none end
            for k, B in enumerate(grid):
                cap = cap_at(S, g, B, top, h)
                cost, br, ok, dvec = solve(rule, S, g, cap, h, 1, n)
                good, margin = verify(S, g, dvec, rule, cap=cap, w=n if rule == "micro" else None) if ok else (False, np.nan)
                closed = min_tasks_mean(S, g, cap) if rule == "mean" and ok else ""
                wr.writerow({"rule": rule, "point": k, "B": f"{B:.10g}", "is_none": int(k == N_GRID - 1),
                             "bstar": f"{B0:.10g}", "feasible": int(ok), "cost": f"{cost:.6f}" if ok else "",
                             "breadth": br if ok else "", "verified": int(good), "margin": f"{margin:.3e}",
                             "closed_form_breadth": closed})
                print(rule, k, f"B {B:.4f}", "feasible", ok, "cost", round(cost, 4) if ok else None,
                      "breadth", br if ok else None, flush=True)
    print("wrote", out, flush=True)


if __name__ == "__main__":
    main()

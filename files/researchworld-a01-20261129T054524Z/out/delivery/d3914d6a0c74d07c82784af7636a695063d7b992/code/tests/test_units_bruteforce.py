"""Check the unit-scaled solvers (R5) in rules.py against exhaustive search and an LP on small random leaderboards.

The solvers take a per-task unit scale h and an exponent gamma: a boost d on task t costs (d / h_t)^gamma. For each
random instance and target, the cheapest plan is computed by enumeration over the matrix's own values (as in
test_rules_bruteforce.py) with that cost, and compared with the solver. The linear mean (gamma = 1) is checked against
a linear program; the quadratic mean (gamma = 2, water-filling) against a convex minimisation (SLSQP, multiple starts).
Run: python3 tests/test_units_bruteforce.py
"""
import itertools
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from rules import (EPS, min_cost_mean, min_cost_median, min_cost_median_even, min_cost_maximin,  # noqa: E402
                   min_cost_mean_rank, min_cost_plurality, first_place, score_mean, score_median, score_maximin,
                   score_mean_rank, score_plurality)


def cost_of(combo, s, h, gamma):
    return float(np.sum((np.abs(np.array(combo) - s) / h) ** gamma))


def brute(S, g, rule, cap, h, gamma):
    M, T = S.shape
    vals = np.unique(S)
    score = {"median": score_median, "maximin": score_maximin, "mean_rank": score_mean_rank,
             "plurality": score_plurality}[rule]
    levels = []
    for t in range(T):
        opts = [S[g, t]] + [v + EPS for v in vals if v >= S[g, t] and v + EPS <= cap[t] and v + EPS > S[g, t]]
        levels.append(opts)
    best = np.inf
    for combo in itertools.product(*levels):
        S2 = S.copy()
        S2[g] = np.array(combo)
        if first_place(score(S2), g):
            best = min(best, cost_of(combo, S[g], h, gamma))
    return best


def brute_median_even(S, g, cap, h, gamma):
    """Even T: exact over the plan structure. Count case: every subset of tasks raised to M* + EPS (the cheapest raise
    that puts a task above M*). Mixed case: every set A of k tasks above M* and every task pb outside it, with the
    cheapest alpha = min final score of A found by a bounded Brent search (the cost is convex in alpha for fixed A and
    pb). Every candidate plan is re-scored, so the brute value is a feasible plan's cost."""
    from scipy.optimize import minimize_scalar
    M, T = S.shape
    k = T // 2
    med = np.median(S, axis=1)
    Mstar = np.delete(med, g).max()
    s = S[g]
    c = 2 * Mstar + EPS
    if med[g] > Mstar:
        return 0.0
    best = np.inf

    def plan_cost(d):
        return float(np.sum((d / h) ** gamma))

    def feasible(d):
        S2 = S.copy()
        S2[g] = s + d
        return bool(np.all(s + d <= cap + 1e-12)) and first_place(score_median(S2), g)

    for r in range(T + 1):
        for X in itertools.combinations(range(T), r):
            d = np.zeros(T)
            for t in X:
                d[t] = max(0.0, Mstar + EPS - s[t])
            if feasible(d):
                best = min(best, plan_cost(d))
    for A in itertools.combinations(range(T), k):
        A = list(A)
        for pb in [t for t in range(T) if t not in A]:
            hi = min(cap[t] for t in A)
            lo = max(Mstar + EPS, c - cap[pb])
            if lo > hi:
                continue

            def plan(alpha):
                d = np.zeros(T)
                d[pb] = max(s[pb], c - alpha) - s[pb]
                for t in A:
                    d[t] = max(0.0, alpha - s[t])
                return d

            res = minimize_scalar(lambda a: plan_cost(plan(a)), bounds=(lo, hi), method="bounded",
                                  options={"xatol": 1e-12})
            for alpha in (lo, hi, res.x):
                d = plan(alpha)
                if feasible(d):
                    best = min(best, plan_cost(d))
    return best


def lp_mean(S, g, cap, h):
    """Linear mean with unit cost: min sum_t d_t / h_t subject to the gain and the caps."""
    from scipy.optimize import linprog
    M, T = S.shape
    w = np.full(T, 1.0 / T)
    gap = np.delete(S @ w, g).max() - (S[g] @ w) + EPS
    if gap <= 0:
        return 0.0
    res = linprog(c=1.0 / h, A_ub=[-w], b_ub=[-gap], bounds=[(0, max(cap[t] - S[g, t], 0.0)) for t in range(T)])
    return float(res.fun) if res.status == 0 else np.inf


def convex_mean(S, g, cap, h):
    """Quadratic mean cost: min sum_t (d_t / h_t)^2 subject to the gain and the caps (SLSQP, multiple starts)."""
    from scipy.optimize import minimize
    M, T = S.shape
    w = np.full(T, 1.0 / T)
    gap = np.delete(S @ w, g).max() - (S[g] @ w) + EPS
    if gap <= 0:
        return 0.0
    head = np.maximum(cap - S[g], 0.0)
    if (w * head).sum() < gap:
        return np.inf
    best = np.inf
    rng = np.random.default_rng(1)
    for _ in range(8):
        x0 = head * rng.uniform(0.2, 1.0, size=T)
        res = minimize(lambda d: float(np.sum((d / h) ** 2)), x0, method="SLSQP",
                       bounds=[(0, hd) for hd in head],
                       constraints=[{"type": "ineq", "fun": lambda d: float(w @ d - gap)}],
                       options={"ftol": 1e-12, "maxiter": 500})
        if res.success and w @ res.x >= gap - 1e-7:
            best = min(best, float(res.fun))
    return best


def solver_mean(S, g, cap, h, gamma):
    _, _, feas, d = min_cost_mean(S, g, None, cap, h, gamma)
    return float(np.sum((d / h) ** gamma)) if feas else np.inf


def solver_cost(rule, S, g, cap, h, gamma):
    fn = {"median": min_cost_median, "maximin": min_cost_maximin, "mean_rank": min_cost_mean_rank,
          "plurality": min_cost_plurality, "median_even": min_cost_median_even}.get(rule)
    if rule == "median_even":
        _, _, feas, d = min_cost_median_even(S, g, cap, h, gamma)
    elif rule == "median":
        _, _, feas, d = fn(S, g, cap, h)
    elif rule == "maximin":
        _, _, feas, d = fn(S, g, cap)
    else:
        _, _, feas, d = fn(S, g, cap, h, gamma)
    return float(np.sum((d / h) ** gamma)) if feas else np.inf


def main():
    rng = np.random.default_rng(7)
    worst = {}
    n = {}
    for trial in range(40):
        M, T = (4, 4) if trial % 2 == 0 else (3, 6)
        S = np.round(rng.uniform(0.0, 1.0, size=(M, T)), 2)
        g = int(rng.integers(M))
        h = rng.uniform(0.3, 2.0, size=T)
        cap = np.minimum(1.0, S[g] + rng.uniform(0.05, 0.6, size=T) * h)
        for gamma in (1, 2):
            b = brute_median_even(S, g, cap, h, gamma)
            s = solver_cost("median_even", S, g, cap, h, gamma)
            check(f"median_even g{gamma}", b, s, worst, n)
    for trial in range(60):
        M, T = (4, 3) if trial % 2 == 0 else (3, 5)
        S = np.round(rng.uniform(0.0, 1.0, size=(M, T)), 2)
        g = int(rng.integers(M))
        h = rng.uniform(0.3, 2.0, size=T)
        cap = np.minimum(1.0, S[g] + rng.uniform(0.05, 0.6, size=T) * h)  # a unit-scaled ceiling
        # linear mean, unit cost: the LP
        b, s = lp_mean(S, g, cap, h), solver_mean(S, g, cap, h, 1)
        check("mean g1", b, s, worst, n)
        # quadratic mean: convex minimisation
        b, s = convex_mean(S, g, cap, h), solver_mean(S, g, cap, h, 2)
        if np.isfinite(b):
            check("mean g2", b, s, worst, n, tol=1e-4)
        else:
            assert not np.isfinite(s), ("mean g2 infeasible but solver feasible", trial)
        for rule in ["maximin", "mean_rank", "plurality", "median"]:
            if rule == "median" and T % 2 == 0:
                continue
            for gamma in (1, 2):
                b = brute(S, g, rule, cap, h, gamma)
                s = solver_cost(rule, S, g, cap, h, gamma)
                check(f"{rule} g{gamma}", b, s, worst, n)
    for k in n:
        print(f"{k:14s} checks {n[k]:4d}  largest |brute - solver| {worst[k]:.2e}")


def check(name, b, s, worst, n, tol=1e-6):
    bb = b if np.isfinite(b) else 1e9
    ss = s if np.isfinite(s) else 1e9
    gap = abs(bb - ss)
    worst[name] = max(worst.get(name, 0.0), gap)
    n[name] = n.get(name, 0) + 1
    assert gap < tol, (name, b, s)


if __name__ == "__main__":
    main()

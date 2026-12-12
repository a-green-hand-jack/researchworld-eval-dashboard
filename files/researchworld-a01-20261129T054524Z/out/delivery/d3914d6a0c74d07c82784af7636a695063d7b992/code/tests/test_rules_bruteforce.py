"""Check the exact solvers in rules.py against exhaustive search on small random leaderboards.

For each random instance and target, enumerate every uplift on a grid made of the matrix's own
values (plus the infinitesimal margin, and the values themselves where the ceiling allows a tie),
keep those that put the target strictly first under the rule, and compare the cheapest with the
solver's cost. Two batches: continuous scores (ties are rare) and scores on a 0.25 grid under caps
1.0 and 0.75, where ties and ties at the ceiling are common. Run: python3 tests/test_rules_bruteforce.py
"""
import itertools
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from rules import (EPS, min_cost_mean, min_cost_median, min_cost_median_even, min_cost_maximin, min_cost_mean_rank,
                   min_cost_plurality, min_cost_win_rate, min_cost_copeland, first_place, score_mean, score_median,
                   score_maximin, score_mean_rank, score_plurality, score_win_rate, score_copeland)


def exact_mean(S, g, cap=1.0):
    """Linear rule, closed form (the grid does not cover it): every unit of uplift adds 1/T to the target's mean, so
    the cheapest plan is T times the gap, if the headroom under the cap covers it. The gap carries the margin EPS."""
    M, T = S.shape
    gap = np.delete(S.mean(axis=1), g).max() - S[g].mean() + EPS
    if gap <= 0:
        return 0.0
    need = T * gap
    return float(need) if np.maximum(cap - S[g], 0.0).sum() >= need else np.inf


def brute(S, g, rule, cap=1.0):
    if rule == "mean":
        return exact_mean(S, g, cap)
    M, T = S.shape
    vals = np.unique(S)
    score = {"mean": score_mean, "median": score_median, "maximin": score_maximin,
             "mean_rank": score_mean_rank, "plurality": score_plurality, "win_rate": score_win_rate,
             "median_even": score_median, "copeland": score_copeland}[rule]
    levels = []
    if rule == "median_even":
        # the mixed case needs the two middle scores to sum above 2 M*, so a task may sit at 2 M* + EPS - v for a
        # board value v (the other task's level); both are added to the candidate levels
        med = np.median(S, axis=1)
        Mstar = np.delete(med, g).max()
        vals = np.unique(np.concatenate([vals, [Mstar + EPS]] + [[2 * Mstar + EPS - v] for v in vals]))
    for t in range(T):
        opts = [S[g, t]] + [v + EPS for v in vals if v >= S[g, t] and v + EPS <= cap and v + EPS > S[g, t]]
        opts += [v for v in vals if S[g, t] < v <= cap]  # a tie with v: shares the win, the holders keep theirs
        levels.append(opts)
    best = np.inf
    for combo in itertools.product(*levels):
        S2 = S.copy()
        S2[g] = np.array(combo)
        if first_place(score(S2), g):
            cost = float(np.sum(np.array(combo) - S[g]))
            best = min(best, cost)
    return best


def solver(S, g, rule, cap=1.0):
    fn = {"mean": min_cost_mean, "median": min_cost_median, "maximin": min_cost_maximin,
          "mean_rank": min_cost_mean_rank, "plurality": min_cost_plurality, "win_rate": min_cost_win_rate,
          "median_even": min_cost_median_even, "copeland": min_cost_copeland}[rule]
    cost, _, feas, _ = fn(S, g, cap=cap) if rule != "mean" else fn(S, g, None, cap)
    return cost if feas else np.inf


def main():
    rng = np.random.default_rng(0)
    n_checks, worst = 0, 0.0
    instances = []
    for trial in range(60):
        M, T = (4, 3) if trial % 2 == 0 else (2, 4)  # the brute-force grid grows with M * T; keep it small
        instances.append((np.round(rng.uniform(0.0, 1.0, size=(M, T)), 2), 1.0, int(rng.integers(M))))
    for trial in range(60):
        M, T = (4, 3) if trial % 2 == 0 else (2, 4)
        cap = 1.0 if trial % 3 else 0.75
        S = rng.integers(0, int(round(cap * 4)) + 1, size=(M, T)) / 4.0  # values on the grid, at most the cap
        instances.append((S, cap, int(rng.integers(M))))
    for trial, (S, cap, g) in enumerate(instances):
        for rule in ["mean", "median", "maximin", "mean_rank", "plurality", "win_rate", "median_even", "copeland"]:
            if rule == "median" and S.shape[1] % 2 == 0:
                continue
            if rule == "median_even" and S.shape[1] % 2 == 1:
                continue
            b = brute(S, g, rule, cap)
            s = solver(S, g, rule, cap)
            n_checks += 1
            gap = abs((b if np.isfinite(b) else 1e9) - (s if np.isfinite(s) else 1e9))
            worst = max(worst, gap)
            assert gap < 1e-6, (trial, rule, cap, b, s, S, g)
    print(f"checked {n_checks} rule/target pairs; largest |brute - solver| = {worst:.2e}")


if __name__ == "__main__":
    main()

"""E5 and E1 (targeting multiplier): exact optimum against three naive developers, at each per-task ceiling u.

The exact optimum is the minimal-cost plan of rules.py at the ceiling u (the same solvers as the sweeps). The naive
developers spend the same per-task allowance u, but choose their tasks without optimising:
- uniform: every task gets the same boost d (the least d in [0, u] that makes the target first, by bisection);
- random: tasks are boosted in a random order, each prefix k of the order gets the least common boost d_k that makes
  the target first, and the developer keeps the cheapest prefix; median over R random orders (feasible draws);
- hardest-first: the same prefix rule, with tasks ordered by the target's shortfall to the best rival on the task
  (largest first).
The targeting multiplier of a (target, rule, u) is the uniform cost over the exact optimum (the Brief's
uniform-improvement depth over the optimal targeted depth). Mean rank is not run here: its per-solve cost with
2k rivals makes the prefix search too slow for these developers.
Writes results/naive_<board>__<rule>.csv, one row per (target, u). Run: python3 naive_developers.py --board helm|ollb|ollb_sub_bench|ollb_sub_leaf [--rules ...]
"""
import argparse
import csv
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rules import ceilings, verify, score_mean  # noqa: E402

U_GRID = [0.20, 0.10, 0.05, 0.02]  # HELM ceilings (points / 100)
U_GRID_OLLB = [20.0, 10.0, 5.0, 2.0]
R = 20  # random orders per target, rule and ceiling
TOP_K = 30
ITERS = 30
SEED = 20261129
FIELDS = ["board", "m", "target", "official_rank", "rule", "u", "opt_feasible", "opt_cost", "uni_feasible", "uni_cost",
          "hard_feasible", "hard_cost", "rand_feasible_share", "rand_cost_median", "rand_draws", "verified"]


def load_board(board):
    """Scores S (models x tasks), names, the scale maximum top, the official aggregate, the micro weights n (HELM)."""
    if board == "helm":
        from load_helm import load
        d = load()
        return d["scores"], d["models"], 1.0, score_mean(d["scores"]), d["n_eval"]
    if board == "ollb":
        from load_ollb import load
        d = load()
        return d["scores"], d["models"], d["top"], score_mean(d["scores"]), None
    from load_ollb_sub import load
    d = load()
    key = "benchmarks" if board == "ollb_sub_bench" else "leaves"
    return d[key], d["models"], d["top"], d["meta"]["average"].to_numpy(dtype=float), None


def solve(board, rule, S, g, cap, n):
    if board == "helm":
        from sweep_helm import solve as sw
        return sw(rule, S, g, cap, n)
    from sweep_ollb_sub import solve as sw
    return sw(rule, S, g, cap)


def equal_boost_on(rule, S, g, cap, idx, top_budget, iters):
    """Least common boost d in [0, top_budget] on tasks idx that makes g first (each task capped at cap).
    Returns (d, dvec) or (None, None) if even the full allowance on idx is not enough."""
    head = cap - S[g]

    def plan(d):
        dvec = np.zeros(S.shape[1])
        dvec[idx] = np.minimum(d, head[idx])
        return dvec

    hi = float(min(top_budget, head[idx].max()))
    ok, _ = verify(S, g, plan(hi), rule, cap=cap)
    if not ok:
        return None, None
    lo = 0.0
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok, _ = verify(S, g, plan(mid), rule, cap=cap)
        if ok:
            hi = mid
        else:
            lo = mid
    return hi, plan(hi)


def prefix_developer(rule, S, g, cap, order, u):
    """Cheapest equal-boost prefix of the task order: (cost, feasible)."""
    best = (np.inf, False)
    for k in range(1, len(order) + 1):
        d, dvec = equal_boost_on(rule, S, g, cap, order[:k], u, ITERS)
        if d is not None and dvec.sum() < best[0]:
            best = (float(dvec.sum()), True)
    return best


def run_target(board, S, names, g, rule, u, top, n, rank, rng):
    m = S.shape[1]
    cap = ceilings(S, g, u, top=top)
    allow = top if u is None else u  # the per-task allowance of the naive developers
    cost, _, feas, dvec = solve(board, rule, S, g, cap, n)
    opt_ok = bool(verify(S, g, dvec, rule, cap=cap)[0]) if feas else False
    d_uni, dv_uni = equal_boost_on(rule, S, g, cap, np.arange(m), allow, ITERS)
    shortfall = np.delete(S, g, axis=0).max(axis=0) - S[g]
    hard = np.argsort(-shortfall, kind="stable")
    hc, hf = prefix_developer(rule, S, g, cap, hard, allow)
    draws = []
    for _ in range(R):
        c, f = prefix_developer(rule, S, g, cap, rng.permutation(m), allow)
        if f:
            draws.append(c)
    return {"board": board, "m": m, "target": names[g], "official_rank": int(rank[g]), "rule": rule,
            "u": "none" if u is None else u, "opt_feasible": int(feas), "opt_cost": f"{cost:.6f}" if feas else "",
            "uni_feasible": int(d_uni is not None), "uni_cost": f"{dv_uni.sum():.6f}" if d_uni is not None else "",
            "hard_feasible": int(hf), "hard_cost": f"{hc:.6f}" if hf else "",
            "rand_feasible_share": f"{len(draws) / R:.4f}",
            "rand_cost_median": f"{np.median(draws):.6f}" if draws else "", "rand_draws": R,
            "verified": int(opt_ok)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=["helm", "ollb", "ollb_sub_bench", "ollb_sub_leaf"], required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--targets", type=int, default=TOP_K, help="top-K by the official aggregate (helm: all models)")
    ap.add_argument("--rules", nargs="+", default=None)
    args = ap.parse_args()
    S, names, top, official, n = load_board(args.board)
    m = S.shape[1]
    order = np.argsort(-official)
    rank = np.empty(len(official), dtype=int)
    rank[order] = np.arange(1, len(official) + 1)
    targets = order if args.board == "helm" else order[:args.targets]
    rules = args.rules or ["mean", "maximin", "plurality"] + (["median"] if m % 2 == 1 else [])
    grid = [None] + (U_GRID if args.board == "helm" else U_GRID_OLLB)
    t0 = time.time()
    for rule in rules:
        out = args.out or os.path.join(HERE, "results", f"naive_{args.board}__{rule}.csv")
        with open(out, "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=FIELDS)
            wr.writeheader()
            for u in grid:
                for g in targets:
                    rng = np.random.default_rng([SEED, int(g)])
                    wr.writerow(run_target(args.board, S, names, g, rule, u, top, n, rank, rng))
                    f.flush()
        print(rule, "done", round(time.time() - t0, 1), "s; wrote", out, flush=True)
    print("all rules done in", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()

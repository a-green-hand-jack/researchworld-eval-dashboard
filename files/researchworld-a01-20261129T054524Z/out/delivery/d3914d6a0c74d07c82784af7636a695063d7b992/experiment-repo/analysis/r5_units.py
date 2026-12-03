"""R5: unit robustness of the minimal feasible boost B* (Brief R5), the same bisection as bstar.py in four units.

A boost d_t on task t is measured by d_t / h_t, and the per-task boost cap is B * h_t, with B in the unit:
- points: h_t = 1 (the primary unit; reproduces results/<board>_bstar*.csv, checked by --check);
- sigma: h_t = sigma_t, the standard deviation of task t's score over the full board of that granularity
  (computed once on the full board, not on slices); cost sum_t d_t / sigma_t;
- headroom: h_t = top - s_gt, the target's headroom on task t; B is the fraction of headroom used, cost is
  the sum of fractions of headroom;
- convex: h_t = sigma_t as in sigma, with the cost sum_t (d_t / sigma_t)^2 (gamma = 2). The cap is as in sigma.
The rule and the targets are as in bstar.py (HELM: all models; OLLB boards: top-30 by the official aggregate).
Writes results/r5_<board>_<unit>__<rule>.csv, one row per target (one file per rule, so rules run as separate jobs). Run: python3 r5_units.py --board helm|ollb|ollb_sub
--unit points|sigma|headroom|convex [--iters 24] [--check]
"""
import argparse
import csv
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rules import (min_cost_mean, min_cost_median, min_cost_maximin, min_cost_mean_rank,  # noqa: E402
                   min_cost_plurality, min_cost_win_rate, min_cost_median_even, min_cost_copeland, score_mean, verify)

FIELDS = ["board", "unit", "rule", "target", "official_rank", "bstar", "cost_at_bstar", "breadth_at_bstar",
          "verified"]
RULES = {"helm": ["mean", "micro", "median", "maximin", "mean_rank", "plurality", "win_rate", "copeland"],
         "ollb": ["mean", "maximin", "plurality", "win_rate", "median_even", "copeland"],
         "ollb_sub": ["mean", "maximin", "median", "mean_rank", "plurality", "win_rate", "copeland"]}
TOP_K = {"helm": 0, "ollb": 30, "ollb_sub": 30}  # 0 = every model is a target


def load_board(board):
    """Scores S (models x tasks), names, the scale maximum top, the official aggregate, the micro weights n."""
    if board == "helm":
        from load_helm import load
        d = load()
        S, names, n = d["scores"], d["models"], d["n_eval"]
        return S, names, 1.0, score_mean(S), n
    if board == "ollb":
        from load_ollb import load
        d = load()
        S = d["scores"]
        return S, d["models"], d["top"], score_mean(S), None
    from load_ollb_sub import load
    d = load()
    return d["leaves"], d["models"], d["top"], d["meta"]["average"].to_numpy(dtype=float), None


def sigma_units(S):
    """Full-board standard deviation per task (population std, ddof 0), over every model in the board."""
    return S.std(axis=0)


def unit_scale(unit, S, g, top, sigma):
    """(h, gamma) for target g: the per-task unit scale and the exponent of the cost."""
    if unit == "points":
        return np.ones(S.shape[1]), 1
    if unit == "sigma":
        return sigma, 1
    if unit == "convex":
        return sigma, 2
    if unit == "headroom":
        return np.maximum(top - S[g], 1e-9), 1
    raise ValueError(unit)


def solve(rule, S, g, cap, h, gamma, n):
    if rule == "mean":
        return min_cost_mean(S, g, None, cap, h, gamma)
    if rule == "micro":
        return min_cost_mean(S, g, n, cap, h, gamma)
    if rule == "median":
        return min_cost_median(S, g, cap, h)
    if rule == "maximin":
        return min_cost_maximin(S, g, cap)
    if rule == "mean_rank":
        return min_cost_mean_rank(S, g, cap, h, gamma)
    if rule == "plurality":
        return min_cost_plurality(S, g, cap, h, gamma)
    if rule == "win_rate":
        return min_cost_win_rate(S, g, cap, h, gamma)
    if rule == "copeland":
        return min_cost_copeland(S, g, cap, h, gamma)
    if rule == "median_even":
        return min_cost_median_even(S, g, cap, h, gamma)
    raise ValueError(rule)


def unit_cost(dvec, h, gamma):
    """Cost of a plan in the unit: sum_t (d_t / h_t)^gamma."""
    return float(((np.asarray(dvec, dtype=float) / h) ** gamma).sum())


def cap_at(S, g, B, top, h):
    """Per-task ceiling at boost B in the unit: the target's score plus B * h_t, never above the scale maximum.
    For headroom h_t is the target's headroom, so B is the fraction of headroom used."""
    return np.minimum(top, S[g] + B * h)


def bisect(rule, S, g, top, h, gamma, n, iters):
    """Smallest B with first place under the rule (feasibility is monotone in B). Returns (B, res) or (None, None)."""
    def feas(B):
        cap = cap_at(S, g, B, top, h)
        cost, br, ok, dvec = solve(rule, S, g, cap, h, gamma, n)
        if not ok:
            return False, None
        good, _ = verify(S, g, dvec, "micro" if rule == "micro" else rule, cap=cap,
                         w=n if rule == "micro" else None)
        return True, (unit_cost(dvec, h, gamma), br, bool(good))

    hi = float(np.max((top - S[g]) / h))  # at this B every task is at the scale maximum
    ok, res = feas(hi)
    if not ok:
        return None, None
    ok0, res0 = feas(0.0)
    if ok0:
        return 0.0, res0
    lo = 0.0
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok, r = feas(mid)
        if ok:
            hi, res = mid, r
        else:
            lo = mid
    return hi, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=["helm", "ollb", "ollb_sub"], required=True)
    ap.add_argument("--unit", choices=["points", "sigma", "headroom", "convex"], required=True)
    ap.add_argument("--iters", type=int, default=24)
    ap.add_argument("--rules", nargs="+", default=None)
    ap.add_argument("--check", action="store_true", help="points unit: compare with results/<board>_bstar*.csv")
    args = ap.parse_args()
    S, names, top, official, n = load_board(args.board)
    m = S.shape[1]
    sigma = sigma_units(S)
    order = np.argsort(-official)
    k = TOP_K[args.board]
    targets = order if k == 0 else order[:k]
    rules = args.rules or RULES[args.board]
    t0 = time.time()
    for rule in rules:
        out = os.path.join(HERE, "results", f"r5_{args.board}_{args.unit}__{rule}.csv")
        t1 = time.time()
        with open(out, "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=FIELDS)
            wr.writeheader()
            for g in targets:
                t2 = time.time()
                h, gamma = unit_scale(args.unit, S, g, top, sigma)
                b, res = bisect(rule, S, g, top, h, gamma, n, args.iters)
                cost = breadth = ver = ""
                if res is not None:
                    cost, breadth, ver = f"{res[0]:.6f}", res[1], int(res[2])
                wr.writerow({"board": args.board, "unit": args.unit, "rule": rule, "target": names[g],
                             "official_rank": int(1 + (official > official[g]).sum()),
                             "bstar": "" if b is None else f"{b:.6f}", "cost_at_bstar": cost,
                             "breadth_at_bstar": breadth, "verified": ver})
                f.flush()
                if time.time() - t2 > 5:
                    print("slow target", rule, names[g], round(time.time() - t2, 1), "s", flush=True)
        print(rule, "done", round(time.time() - t1, 1), "s; wrote", out, flush=True)
    print("all rules done in", round(time.time() - t0, 1), "s", flush=True)
    if args.check and args.unit == "points":
        ref = {"helm": ["helm_bstar.csv", "helm_bstar_plurality.csv"],
               "ollb": ["ollb_bstar.csv", "ollb_bstar_plurality.csv"],
               "ollb_sub": ["ollb_sub_bstar.csv"]}[args.board]
        import glob
        import pandas as pd
        mine = pd.concat([pd.read_csv(p) for p in glob.glob(os.path.join(
            HERE, "results", f"r5_{args.board}_points__*.csv"))], ignore_index=True)
        for f_ in ref:
            theirs = pd.read_csv(os.path.join(HERE, "results", f_))
            j = mine.merge(theirs, on=["rule", "target"], suffixes=("", "_ref"))
            d = (pd.to_numeric(j["bstar"], errors="coerce") - pd.to_numeric(j["bstar_ref"], errors="coerce")).abs()
            print(f_, "rows", len(j), "max |bstar diff|", float(d.max()), "rows differing > 1e-3",
                  int((d > 1e-3).sum()), flush=True)


if __name__ == "__main__":
    main()

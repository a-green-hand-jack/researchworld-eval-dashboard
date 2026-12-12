"""Minimal targeted investment for the top-K models of the Open LLM Leaderboard (m = 6 benchmarks).

Targets are the top-K entries of the main slice by the official aggregate (unweighted mean of the six
normalised benchmark scores). For each rule the cheapest investment that makes the target strictly first
is computed for each per-benchmark ceiling u in points (u = None: scale maximum only), checked by re-scoring,
and written to results/ollb_m6_sweep.csv. Rules: the official mean and the minimum (maximin). The median
(even m) and mean rank (rival set of ~2k entries) are not run here; see the analysis notes.
"""
import argparse
import csv
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from load_ollb import load  # noqa: E402
from rules import (ceilings, min_cost_mean, min_cost_maximin, min_cost_plurality, verify, score_mean,  # noqa: E402
                   score_maximin)

RULES = ["mean", "maximin"]
U_GRID = [None, 20.0, 10.0, 5.0, 2.0]
TOP_K = 30


def solve(rule, S, g, cap):
    if rule == "mean":
        return min_cost_mean(S, g, None, cap)
    if rule == "maximin":
        return min_cost_maximin(S, g, cap)
    if rule == "plurality":  # not in RULES: run by sweep_plurality.py; used by bstar.py
        return min_cost_plurality(S, g, cap)
    raise ValueError(rule)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice", default="main")
    ap.add_argument("--top", type=int, default=TOP_K)
    ap.add_argument("--out", default=os.path.join(HERE, "results", "ollb_m6_sweep.csv"))
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    d = load(slice=args.slice)
    S, names, top = d["scores"], d["models"], d["top"]
    official = score_mean(S)
    targets = np.argsort(-official)[:args.top]
    fields = ["rule", "u", "target", "official_rank", "cost", "breadth", "feasible", "verified", "margin"]
    t0 = time.time()
    with open(args.out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=fields)
        wr.writeheader()
        for rule in RULES:
            for u in U_GRID:
                for g in targets:
                    cap = ceilings(S, g, u, top=top)
                    cost, br, feas, dvec = solve(rule, S, g, cap)
                    ok, margin = verify(S, g, dvec, rule, cap=cap) if feas else (False, float("nan"))
                    wr.writerow({"rule": rule, "u": "none" if u is None else u, "target": names[g],
                                 "official_rank": int(1 + (official > official[g]).sum()),
                                 "cost": "" if not feas else f"{cost:.6f}", "breadth": br if feas else "",
                                 "feasible": int(feas), "verified": int(ok), "margin": f"{margin:.3e}"})
    print("wrote", args.out, "in", round(time.time() - t0, 1), "s; slice", args.slice, "rows", len(S))


if __name__ == "__main__":
    main()

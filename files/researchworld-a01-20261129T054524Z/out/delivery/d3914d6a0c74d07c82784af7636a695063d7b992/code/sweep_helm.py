"""Minimal targeted investment for every model on the HELM MMLU v1.13.0 subject leaderboard.

For each aggregation rule and each per-subject achievable-uplift ceiling u, computes for every
target model the cheapest investment that makes it strictly first, checks the solution by
re-scoring, and writes one row per (rule, u, target) to results/helm_mmlu_sweep.csv.
"""
import argparse
import csv
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from load_helm import load  # noqa: E402
from rules import (ceilings, min_cost_mean, min_cost_median, min_cost_maximin,  # noqa: E402
                   min_cost_mean_rank, min_cost_plurality, min_cost_copeland, score_mean, verify, first_place,
                   SCORE)

RULES = ["mean", "micro", "median", "maximin", "mean_rank"]
U_GRID = [None, 0.20, 0.10, 0.05, 0.02]


def solve(rule, S, g, cap, n):
    if rule == "mean":
        return min_cost_mean(S, g, None, cap)
    if rule == "micro":
        return min_cost_mean(S, g, n, cap)
    if rule == "median":
        return min_cost_median(S, g, cap)
    if rule == "maximin":
        return min_cost_maximin(S, g, cap)
    if rule == "mean_rank":
        return min_cost_mean_rank(S, g, cap)
    if rule == "plurality":  # not in RULES: run by sweep_plurality.py; used by r1_common_b.py
        return min_cost_plurality(S, g, cap)
    if rule == "copeland":  # not in RULES: used by r1_common_b.py
        return min_cost_copeland(S, g, cap)
    raise ValueError(rule)


def current_rank(rule, S, n, g):
    if rule == "micro":
        sc = score_mean(S, n)
    else:
        sc = SCORE[rule](S) if rule != "mean" else score_mean(S)
    return int(1 + (sc > sc[g]).sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "results", "helm_mmlu_sweep.csv"))
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    d = load()
    S, names, n = d["scores"], d["models"], d["n_eval"]
    fields = ["rule", "u", "target", "current_rank", "cost", "breadth", "feasible", "verified", "margin"]
    t0 = time.time()
    with open(args.out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=fields)
        wr.writeheader()
        for rule in RULES:
            for u in U_GRID:
                for g in range(S.shape[0]):
                    cap = ceilings(S, g, u)
                    cost, br, feas, dvec = solve(rule, S, g, cap, n)
                    if feas:
                        ok, margin = verify(S, g, dvec, rule,
                                            cap=cap, w=n if rule == "micro" else None)
                    else:
                        ok, margin = False, float("nan")
                    wr.writerow({"rule": rule, "u": "none" if u is None else u, "target": names[g],
                                 "current_rank": current_rank(rule, S, n, g),
                                 "cost": "" if not feas else f"{cost:.6f}", "breadth": br if feas else "",
                                 "feasible": int(feas), "verified": int(ok), "margin": f"{margin:.3e}"})
    print("wrote", args.out, "in", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()

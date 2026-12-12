"""Minimal targeted investment on the Open LLM Leaderboard at two granularities on the same models (E2).

Board m = 6: the six benchmark group scores (raw points). Board m = 37: the disjoint leaf sub-tasks (load_ollb_sub.py).
Targets are the top-K entries of the main slice by the official aggregate (contents, normalised), as in the
m = 6 analysis. For each rule (mean, maximin, and median where m is odd) and each per-task ceiling u in points
(u = none: the scale maximum only) the cheapest plan that makes the target strictly first is computed, checked
by re-scoring, and written to results/ollb_sub_sweep.csv. Mean rank and plurality (0/1 MILPs, rival sets of ~2k
entries on the leaf board) run with --rules mean_rank plurality --out results/ollb_sub_sweep_milp.csv.
"""
import argparse
import csv
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from load_ollb_sub import load  # noqa: E402
from rules import (ceilings, min_cost_mean, min_cost_median, min_cost_maximin, min_cost_mean_rank,  # noqa: E402
                   min_cost_plurality, min_cost_copeland, verify)

U_GRID = [None, 20.0, 10.0, 5.0, 2.0]
TOP_K = 30


def solve(rule, S, g, cap):
    if rule == "mean":
        return min_cost_mean(S, g, None, cap)
    if rule == "median":
        return min_cost_median(S, g, cap)
    if rule == "maximin":
        return min_cost_maximin(S, g, cap)
    if rule == "mean_rank":
        return min_cost_mean_rank(S, g, cap)
    if rule == "plurality":
        return min_cost_plurality(S, g, cap)
    if rule == "copeland":  # not in the sweep's rules: used by r1_r4_ollb_sub.py
        return min_cost_copeland(S, g, cap)
    raise ValueError(rule)


def run_board(board, S, names, targets, rank, top, wr, rules):
    m = S.shape[1]
    for rule in rules:
        if rule == "median" and m % 2 == 0:  # the median rule is run for odd m only (see the module notes)
            continue
        for u in U_GRID:
            for g in targets:
                cap = ceilings(S, g, u, top=top)
                cost, br, feas, dvec = solve(rule, S, g, cap)
                ok = verify(S, g, dvec, rule, cap=cap)[0] if feas else False
                wr.writerow({"board": board, "m": m, "rule": rule, "u": "none" if u is None else u,
                             "target": names[g], "official_rank": int(rank[g]),
                             "feasible": int(feas), "cost": f"{cost:.6f}" if feas else "",
                             "breadth": br if feas else "", "breadth_frac": f"{br / m:.6f}" if feas else "",
                             "verified": int(ok)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=TOP_K)
    ap.add_argument("--out", default=os.path.join(HERE, "results", "ollb_sub_sweep.csv"))
    ap.add_argument("--rules", nargs="+", default=["mean", "maximin", "median"],
                    help="mean, maximin, median (odd m only), mean_rank, plurality")
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    d = load()
    official = d["meta"]["average"].to_numpy(dtype=float)
    order = np.argsort(-official)
    targets = list(order[:args.top])
    rank = np.empty(len(official), dtype=int)
    rank[order] = np.arange(1, len(official) + 1)
    names = d["models"]
    fields = ["board", "m", "rule", "u", "target", "official_rank", "feasible", "cost", "breadth", "breadth_frac",
              "verified"]
    t0 = time.time()
    with open(args.out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=fields)
        wr.writeheader()
        run_board("benchmarks", d["benchmarks"], names, targets, rank, d["top"], wr, args.rules)
        print("benchmarks done", round(time.time() - t0, 1), "s", flush=True)
        run_board("leaves", d["leaves"], names, targets, rank, d["top"], wr, args.rules)
        print("leaves done", round(time.time() - t0, 1), "s", flush=True)
    print("entries", len(names), "dropped", d["dropped"], "targets", len(targets))
    print("wrote", args.out, "in", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()

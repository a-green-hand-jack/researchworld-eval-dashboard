"""Robustness of the HELM MMLU v1.13.0 price to the task set: random task subsets of several sizes (the
benchmark-lottery style draw), leave-one-subject-out at m = 57, and a bootstrap over subjects.

Targets are the top-K models by the official (macro) mean on the full board, fixed across draws so that
rules and draws are paired. Writes results/helm_robust_<mode>.csv with one row per (draw, rule, u, target).
Run: python3 robust_helm.py --mode subsets|loo|boot [--draws N] [--top K] [--rules ...]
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
from sweep_helm import solve, RULES  # noqa: E402

ROBUST_RULES = RULES + ["plurality"]  # plurality is solved in sweep_helm.solve; added to the designs in T4
from rules import ceilings, verify, score_mean  # noqa: E402

U_GRID = [None, 0.10, 0.05]
SIZES = [5, 11, 23]  # odd sizes so that the median is the middle value; m = 57 is the full board
FIELDS = ["mode", "draw", "m", "rule", "u", "target", "official_rank", "feasible", "cost", "breadth", "verified"]


def run_draws(S, n, names, cols_list, targets, rules, mode, label, wr, draw_ids, m):
    official = score_mean(S)
    for draw, cols in zip(draw_ids, cols_list):
        Ss, ns = S[:, cols], n[cols]
        for rule in rules:
            if rule == "median" and len(cols) % 2 == 0:
                continue  # the median rule is defined here for odd m only (m = 56 leave-one-out is skipped)
            for u in U_GRID:
                for g in targets:
                    cap = ceilings(Ss, g, u)
                    cost, br, feas, dvec = solve(rule, Ss, g, cap, ns)
                    ok = False
                    if feas:
                        ok, _ = verify(Ss, g, dvec, rule, cap=cap,
                                       w=ns if rule == "micro" else None)
                    wr.writerow({"mode": mode, "draw": draw, "m": m, "rule": rule,
                                 "u": "none" if u is None else u, "target": names[g],
                                 "official_rank": int(1 + (official > official[g]).sum()),
                                 "feasible": int(feas), "cost": f"{cost:.6f}" if feas else "",
                                 "breadth": br if feas else "", "verified": int(ok)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["subsets", "loo", "boot"], required=True)
    ap.add_argument("--draws", type=int, default=20)
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--rules", nargs="+", default=ROBUST_RULES)
    ap.add_argument("--seed", type=int, default=20261129)
    args = ap.parse_args()
    d = load()
    S, names, n = d["scores"], d["models"], d["n_eval"]
    T = S.shape[1]
    official = score_mean(S)
    targets = list(np.argsort(-official)[:args.top])
    rng = np.random.default_rng(args.seed)
    out = os.path.join(HERE, "results", f"helm_robust_{args.mode}.csv")
    t0 = time.time()
    with open(out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS)
        wr.writeheader()
        if args.mode == "subsets":
            for m in SIZES:
                draws = [np.sort(rng.choice(T, size=m, replace=False)) for _ in range(args.draws)]
                run_draws(S, n, names, draws, targets, args.rules, "subsets", f"m{m}", wr,
                          list(range(args.draws)), m)
                print("m", m, "done", round(time.time() - t0, 1), "s", flush=True)
        elif args.mode == "loo":
            draws = [np.delete(np.arange(T), j) for j in range(T)]
            run_draws(S, n, names, draws, targets, args.rules, "loo", "m56", wr, list(range(T)), T - 1)
        else:
            draws = [np.sort(rng.integers(0, T, size=T)) for _ in range(args.draws)]
            run_draws(S, n, names, draws, targets, args.rules, "boot", "m57", wr, list(range(args.draws)), T)
    print("wrote", out, "in", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()

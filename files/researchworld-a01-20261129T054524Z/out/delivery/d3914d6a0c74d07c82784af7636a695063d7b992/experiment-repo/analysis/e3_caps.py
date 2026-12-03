"""E3 cap sweeps for the rules the delivered figures still lack: the cheapest plan that makes each target first at each
per-task ceiling u, as sweep_helm.py and sweep_ollb.py do, for win rate and Copeland on every board, and for the
median (even m) and mean rank on the six-benchmark boards (figtab request, experiment-repo#4, item 1).

Boards: helm (every model, m = 57), ollb_main (the six normalised benchmarks of contents, top-30 targets, m = 6),
ollb_sub_bench (the six raw benchmark group scores, top-30, m = 6), ollb_sub_leaves (the 37 raw leaves, top-30, m = 37).
Ceilings are as in the sweeps: u = none is the scale maximum only, otherwise the target's score plus u (points; HELM
u in accuracy points as a fraction, 0.20 to 0.02; OLLB u in points, 20 to 2). Columns are those of helm_mmlu_sweep.csv
(current_rank is the target's rank under the rule's own score on the board); the file is results/<board>_caps_sweep.csv.

Run: python3 e3_caps.py --board helm|ollb_main|ollb_sub_bench|ollb_sub_leaves [--rules ...]
"""
import argparse
import csv
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rules import (ceilings, min_cost_win_rate, min_cost_copeland, min_cost_median_even, min_cost_mean_rank,  # noqa: E402
                   verify, SCORE)

HELM_U = [None, 0.20, 0.10, 0.05, 0.02]
OLLB_U = [None, 20.0, 10.0, 5.0, 2.0]
TOP_K = 30
RULES = {"helm": ["win_rate", "copeland"],
         "ollb_main": ["win_rate", "copeland", "median_even", "mean_rank"],
         "ollb_sub_bench": ["win_rate", "copeland", "median_even", "mean_rank"],
         "ollb_sub_leaves": ["win_rate", "copeland"]}
FIELDS = ["rule", "u", "target", "current_rank", "cost", "breadth", "feasible", "verified", "margin"]


def solve(rule, S, g, cap):
    if rule == "win_rate":
        return min_cost_win_rate(S, g, cap)
    if rule == "copeland":
        return min_cost_copeland(S, g, cap)
    if rule == "median_even":
        return min_cost_median_even(S, g, cap)
    if rule == "mean_rank":
        return min_cost_mean_rank(S, g, cap)
    raise ValueError(rule)


def load_board(board):
    """Scores (models x tasks), model names, the scale maximum, the target indices and the U grid."""
    if board == "helm":
        from load_helm import load
        d = load()
        S = d["scores"]
        return S, d["models"], 1.0, list(range(S.shape[0])), HELM_U
    from load_ollb_sub import load as load_sub
    from load_ollb import load as load_main
    if board == "ollb_main":
        d = load_main(slice="main")
        S = d["scores"]
        official = S.mean(axis=1)
        return S, d["models"], d["top"], list(np.argsort(-official)[:TOP_K]), OLLB_U
    d = load_sub()
    official = d["meta"]["average"].to_numpy(dtype=float)
    S = d["benchmarks"] if board == "ollb_sub_bench" else d["leaves"]
    return S, d["models"], d["top"], list(np.argsort(-official)[:TOP_K]), OLLB_U


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=list(RULES), required=True)
    ap.add_argument("--rules", nargs="+", default=None)
    args = ap.parse_args()
    rules = args.rules or RULES[args.board]
    S, names, top, targets, U_GRID = load_board(args.board)
    if "median_even" in rules:
        assert S.shape[1] % 2 == 0, "median for even m only"
    out = os.path.join(HERE, "results", f"{args.board}_caps_sweep.csv")
    t0 = time.time()
    with open(out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS)
        wr.writeheader()
        for rule in rules:
            sc = SCORE[rule](S)
            for u in U_GRID:
                for g in targets:
                    cap = ceilings(S, g, u, top=top)
                    cost, br, feas, dvec = solve(rule, S, g, cap)
                    ok, margin = verify(S, g, dvec, rule, cap=cap) if feas else (False, float("nan"))
                    rank = int(1 + (sc > sc[g]).sum())
                    wr.writerow({"rule": rule, "u": "none" if u is None else u, "target": names[g],
                                 "current_rank": rank, "cost": "" if not feas else f"{cost:.6f}",
                                 "breadth": br if feas else "", "feasible": int(feas), "verified": int(ok),
                                 "margin": f"{margin:.3e}"})
                    f.flush()
            print("rule", rule, "done", round(time.time() - t0, 1), "s", flush=True)
    print("wrote", out, "in", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()

"""Minimal feasible per-task boost B*_A(t) for each rule A and target t, by bisection.

Feasibility of first place is monotone in the per-task ceiling u (a larger u only enlarges the cap), so the
smallest u at which the rule's minimal-cost plan exists is found by bisection on [0, top]. The bisection
keeps the feasible end, so the reported B* is an upper bound within top / 2**iters of the true threshold.
The cost and breadth at B* are reported too (the price at the minimal boost). Writes results/<board>_bstar.csv.
Run: python3 bstar.py --board helm|ollb|ollb_sub [--iters 18] [--top-k K]
`ollb_sub` is the 37-leaf board of the same models (load_ollb_sub.py); targets and official ranks are by the
contents official aggregate there.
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

FIELDS = ["board", "rule", "target", "official_rank", "bstar", "cost_at_bstar", "breadth_at_bstar", "verified"]


def feasible_at(solve, S, g, u, top, extra):
    cap = ceilings(S, g, u, top=top)
    cost, br, feas, dvec = solve(S, g, cap, extra)
    if not feas:
        return False, None
    ok, _ = verify(S, g, dvec, extra["verify_rule"], cap=cap, w=extra.get("w"))
    return True, (cost, br, bool(ok))


def bisect(solve, S, g, top, iters, extra):
    hi = top
    ok_hi, res_hi = feasible_at(solve, S, g, hi, top, extra)
    if not ok_hi:
        return None, None
    lo = 0.0
    if feasible_at(solve, S, g, 0.0, top, extra)[0]:
        return 0.0, feasible_at(solve, S, g, 0.0, top, extra)[1]
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok, res = feasible_at(solve, S, g, mid, top, extra)
        if ok:
            hi, res_hi = mid, res
        else:
            lo = mid
    return hi, res_hi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=["helm", "ollb", "ollb_sub"], required=True)
    ap.add_argument("--iters", type=int, default=18)
    ap.add_argument("--top-k", type=int, default=0, help="targets: top-K by official mean (0 = all)")
    ap.add_argument("--rules", nargs="+", default=None, help="subset of rules (default: all of the board)")
    ap.add_argument("--out", default=None, help="output CSV (default: results/<board>_bstar.csv)")
    args = ap.parse_args()
    if args.board == "helm":
        from load_helm import load
        from sweep_helm import solve as sw_solve
        from sweep_helm import RULES
        d = load()
        S, names, n = d["scores"], d["models"], d["n_eval"]
        top = 1.0
        rules = args.rules or RULES

        def make_solve(rule):
            def f(Sx, g, cap, extra):
                return sw_solve(rule, Sx, g, cap, n)
            return f
        rule_extra = {r: {"verify_rule": "micro" if r == "micro" else r, "w": n if r == "micro" else None}
                      for r in rules}
    elif args.board == "ollb_sub":
        from load_ollb_sub import load
        from sweep_ollb_sub import solve as sub_solve
        d = load()
        S, names = d["leaves"], d["models"]
        top = d["top"]
        rules = args.rules or ["mean", "maximin"] + (["median"] if S.shape[1] % 2 else [])

        def make_solve(rule):
            def f(Sx, g, cap, extra):
                return sub_solve(rule, Sx, g, cap)
            return f
        rule_extra = {r: {"verify_rule": r, "w": None} for r in rules}
    else:
        from load_ollb import load
        from sweep_ollb import solve as ol_solve
        d = load()
        S, names = d["scores"], d["models"]
        top = d["top"]
        rules = args.rules or ["mean", "maximin"]

        def make_solve(rule):
            def f(Sx, g, cap, extra):
                return ol_solve(rule, Sx, g, cap)
            return f
        rule_extra = {r: {"verify_rule": r, "w": None} for r in rules}
    if args.board == "ollb_sub":
        official = d["meta"]["average"].to_numpy(dtype=float)  # the official (contents) aggregate ranks the targets
    else:
        official = score_mean(S)
    order = np.argsort(-official)
    targets = order if args.top_k == 0 else order[:args.top_k]
    out = args.out or os.path.join(HERE, "results", f"{args.board}_bstar.csv")
    t0 = time.time()
    with open(out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS)
        wr.writeheader()
        for rule in rules:
            solve = make_solve(rule)
            for g in targets:
                b, res = bisect(solve, S, g, top, args.iters, rule_extra[rule])
                cost = breadth = ver = ""
                if res is not None:
                    cost, breadth, ver = f"{res[0]:.6f}", res[1], int(res[2])
                wr.writerow({"board": args.board, "rule": rule, "target": names[g],
                             "official_rank": int(1 + (official > official[g]).sum()),
                             "bstar": "" if b is None else f"{b:.6f}", "cost_at_bstar": cost,
                             "breadth_at_bstar": breadth, "verified": ver})
    print("wrote", out, "in", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()

"""Minimal targeted investment for plurality of task wins (the rule of rules.min_cost_plurality).

Same design as sweep_helm.py and sweep_ollb.py: each target, each per-task ceiling u, the exact cheapest plan,
checked by re-scoring with the rule. Plurality is coupled across tasks (a win is taken from every rival that
holds it), so it is solved as a 0/1 integer program rather than task by task.
HELM: every model as a target (u grid as in sweep_helm.py). OLLB: top-30 main-slice targets (u grid in points).
Writes results/<board>_plurality_sweep.csv in the same columns as the other sweeps.
Run: python3 sweep_plurality.py --board helm|ollb
"""
import argparse
import csv
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rules import ceilings, min_cost_plurality, verify, score_plurality  # noqa: E402

U_GRID = {"helm": [None, 0.20, 0.10, 0.05, 0.02], "ollb": [None, 20.0, 10.0, 5.0, 2.0]}
TOP_K = 30


def load_board(board):
    if board == "helm":
        from load_helm import load
        d = load()
        return d["scores"], d["models"]
    from load_ollb import load
    d = load()
    S, names = d["scores"], d["models"]
    order = [i for i in sorted(range(S.shape[0]), key=lambda i: -S[i].mean())][:TOP_K]
    return S, names, order


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=["helm", "ollb"], required=True)
    args = ap.parse_args()
    out = os.path.join(HERE, "results", f"{args.board}_plurality_sweep.csv")
    if args.board == "helm":
        S, names = load_board(args.board)
        targets, top = list(range(S.shape[0])), 1.0
    else:
        S, names, targets = load_board(args.board)
        top = 100.0  # the OLLB scale maximum (normalised 0-100)
    fields = ["rule", "u", "target", "current_rank", "cost", "breadth", "feasible", "verified", "margin"]
    t0 = time.time()
    with open(out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=fields)
        wr.writeheader()
        for u in U_GRID[args.board]:
            for g in targets:
                cap = ceilings(S, g, u, top=top)
                cost, br, feas, dvec = min_cost_plurality(S, g, cap)
                if feas:
                    ok, margin = verify(S, g, dvec, "plurality", cap=cap)
                else:
                    ok, margin = False, float("nan")
                rank = int(1 + (score_plurality(S) > score_plurality(S)[g]).sum())
                wr.writerow({"rule": "plurality", "u": "none" if u is None else u, "target": names[g],
                             "current_rank": rank, "cost": "" if not feas else f"{cost:.6f}",
                             "breadth": br if feas else "", "feasible": int(feas), "verified": int(ok),
                             "margin": f"{margin:.3e}"})
    print("wrote", out, "in", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()

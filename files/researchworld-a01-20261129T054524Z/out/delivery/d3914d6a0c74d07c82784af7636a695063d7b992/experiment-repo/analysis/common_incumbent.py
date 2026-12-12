"""Incumbent control on HELM MMLU: price against a common fixed incumbent set.

The own-leader price (sweep_helm.py) asks each rule to beat its own best rival, so a rule whose leader is
weaker looks cheaper. Here every rule must put the target strictly first against the same K incumbents: the K
models with the highest official macro mean, excluding the target. The rest of the board is ignored. Writes
results/helm_common_incumbent_K<K>.csv for all 79 targets, 5 rules and the u grid of the main sweep.
Run: python3 common_incumbent.py --k 10
"""
import argparse
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from load_helm import load  # noqa: E402
from sweep_helm import solve, RULES, U_GRID  # noqa: E402
from rules import ceilings, verify, score_mean  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=10)
    args = ap.parse_args()
    d = load()
    S, names, n = d["scores"], d["models"], d["n_eval"]
    official = score_mean(S)
    order = np.argsort(-official)
    out = os.path.join(HERE, "results", f"helm_common_incumbent_K{args.k}.csv")
    with open(out, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["rule", "u", "target", "official_rank", "k_incumbents", "feasible", "cost", "breadth", "verified"])
        for g in range(S.shape[0]):
            inc = [m for m in order if m != g][:args.k]
            rows = [g] + inc  # local index 0 is the target
            Ss = S[rows]
            ns = n
            for rule in RULES:
                for u in U_GRID:
                    cap = ceilings(Ss, 0, u)
                    cost, br, feas, dvec = solve(rule, Ss, 0, cap, ns)
                    ok = verify(Ss, 0, dvec, rule, cap=cap, w=ns if rule == "micro" else None)[0] if feas else False
                    wr.writerow([rule, "none" if u is None else u, names[g],
                                 int(1 + (official > official[g]).sum()), args.k, int(feas),
                                 f"{cost:.6f}" if feas else "", br if feas else "", int(ok)])
    print("wrote", out)


if __name__ == "__main__":
    main()

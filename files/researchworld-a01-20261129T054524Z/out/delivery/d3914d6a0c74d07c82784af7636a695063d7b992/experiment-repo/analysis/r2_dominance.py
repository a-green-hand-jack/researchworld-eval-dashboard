"""Pre-registered check R2 of the Brief (no dominance): is one rule the cheapest target-first rule for at least 90% of
targets? For each board, ceiling u and target, the cheapest rule is the one with the strictly lowest cost among the
rules that are all feasible for that target; targets where some rule is infeasible are reported as not all feasible,
and the shares use the targets feasible under every rule of the board (so no rule is favoured by missing plans).
Shares carry a 95% bootstrap over targets (tables.ci with the mean). Refuted if any rule's share is at least 0.90.
Writes results/r2_dominance.csv. Run: python3 r2_dominance.py
"""
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tables import ci, read_sweeps  # noqa: E402

RES = os.path.join(HERE, "results")
THRESH = 0.90


def cheapest_shares(df, board, rules, u_list):
    rows = []
    for u in u_list:
        sub = df[(df["u"] == u) & (df["rule"].isin(rules))]
        wide = sub.pivot(index="target", columns="rule", values=["cost", "feasible"])
        all_feas = wide["feasible"][rules].eq(1).all(axis=1)
        n_all = int(all_feas.sum())
        cost = wide["cost"][rules].apply(pd.to_numeric, errors="coerce")[all_feas]
        best = cost.min(axis=1)
        is_best = cost.eq(best, axis=0)
        unique = is_best.sum(axis=1) == 1
        for r in rules:
            cheap = (is_best[r] & unique).astype(float)
            lo, hi = ci(cheap, stat=lambda x, axis=None: x.mean(axis=axis))
            rows.append({"board": board, "u": u, "rule": r, "targets_all_feasible": n_all,
                         "targets_total": wide.shape[0], "share_unique_cheapest": float(cheap.mean()),
                         "share_ci_lo": lo, "share_ci_hi": hi, "ties_at_min": int((~unique).sum()),
                         "refuted_at_90": bool(cheap.mean() >= THRESH)})
    return rows


def main():
    helm = read_sweeps(os.path.join(RES, "helm_mmlu_sweep.csv"), os.path.join(RES, "helm_plurality_sweep.csv"))
    helm["cost"] = pd.to_numeric(helm["cost"], errors="coerce")
    ollb = read_sweeps(os.path.join(RES, "ollb_m6_sweep.csv"), os.path.join(RES, "ollb_plurality_sweep.csv"))
    sub = read_sweeps(os.path.join(RES, "ollb_sub_sweep.csv"), os.path.join(RES, "ollb_sub_sweep_milp.csv"))
    ollb = pd.concat([ollb, sub[(sub["board"] == "benchmarks") & (sub["rule"] == "mean_rank")]], ignore_index=True)
    ollb["cost"] = pd.to_numeric(ollb["cost"], errors="coerce")
    leaves = sub[sub["board"] == "leaves"].copy()
    leaves["cost"] = pd.to_numeric(leaves["cost"], errors="coerce")
    rows = []
    rows += cheapest_shares(helm, "helm", ["mean", "micro", "median", "maximin", "mean_rank", "plurality"],
                            ["none", "0.1"])
    rows += cheapest_shares(ollb, "ollb_benchmarks", ["mean", "maximin", "plurality", "mean_rank"], ["none", "10.0"])
    rows += cheapest_shares(leaves, "ollb_leaves", ["mean", "maximin", "median", "mean_rank", "plurality"],
                            ["none", "10.0"])
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "r2_dominance.csv"), index=False)
    pd.set_option("display.width", 200)
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main()

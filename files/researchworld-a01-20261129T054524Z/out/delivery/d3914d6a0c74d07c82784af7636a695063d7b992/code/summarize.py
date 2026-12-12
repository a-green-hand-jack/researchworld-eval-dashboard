"""Summaries of the sweep tables: feasibility, price and breadth per rule and ceiling, and paired
comparisons of rules across targets (fraction of targets where one rule is cheaper, median log price ratio,
Kendall tau of the rule orderings over targets).

Reads results/<board>_sweep.csv written by sweep_helm.py and sweep_ollb.py, and results/<board>_plurality_sweep.csv
written by sweep_plurality.py when present. Prints tables; no data are written.
"""
import argparse
import itertools
import os

import numpy as np
import pandas as pd
from scipy.stats import kendalltau

HERE = os.path.dirname(os.path.abspath(__file__))


def load_sweep(path):
    df = pd.read_csv(path, dtype={"u": str})
    df["cost"] = pd.to_numeric(df["cost"], errors="coerce")
    df["breadth"] = pd.to_numeric(df["breadth"], errors="coerce")
    assert (df.loc[df["feasible"] == 1, "verified"] == 1).all(), "a feasible plan failed re-scoring"
    return df


def per_rule(df, m):
    g = df.groupby(["u", "rule"], sort=False)
    out = pd.DataFrame({
        "targets": g.size(),
        "feasible": g["feasible"].sum(),
        "cost_median": g["cost"].median(),
        "cost_p90": g["cost"].quantile(0.9),
        "breadth_median": g["breadth"].median(),
    })
    out["breadth_frac_median"] = out["breadth_median"] / m
    return out


def paired(df, rules, u):
    sub = df[df["u"] == u].pivot(index="target", columns="rule", values="cost")
    rows = []
    for a, b in itertools.permutations(rules, 2):
        both = sub[[a, b]].dropna()
        if len(both) == 0:
            continue
        ratio = np.log(both[a].clip(lower=1e-12) / both[b].clip(lower=1e-12))
        rows.append({"u": u, "A": a, "B": b, "n_both": len(both),
                     "frac_A_cheaper": float((both[a] < both[b]).mean()),
                     "median_log_ratio": float(ratio.median())})
    return rows


def kendall(df, rules, u):
    sub = df[df["u"] == u].pivot(index="target", columns="rule", values="cost")
    out = {}
    for a, b in itertools.combinations(rules, 2):
        both = sub[[a, b]].dropna()
        if len(both) > 2:
            out[(a, b)] = float(kendalltau(both[a], both[b]).statistic)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=["helm", "ollb"], required=True)
    ap.add_argument("--m", type=int, required=True)
    args = ap.parse_args()
    path = os.path.join(HERE, "results", f"{args.board}_{'mmlu' if args.board == 'helm' else 'm6'}_sweep.csv")
    df = load_sweep(path)
    plur = os.path.join(HERE, "results", f"{args.board}_plurality_sweep.csv")
    if os.path.exists(plur):
        df = pd.concat([df, load_sweep(plur)], ignore_index=True)
    rules = list(dict.fromkeys(df["rule"]))
    pd.set_option("display.width", 200)
    print(per_rule(df, args.m).round(4).to_string())
    for u in list(dict.fromkeys(df["u"])):
        rows = paired(df, rules, u)
        if rows:
            print(f"\npaired, u={u}")
            print(pd.DataFrame(rows).round(3).to_string(index=False))
        kt = kendall(df, rules, u)
        print(f"Kendall tau of cost orderings, u={u}:", {f"{a}~{b}": round(v, 3) for (a, b), v in kt.items()})


if __name__ == "__main__":
    main()

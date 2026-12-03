"""E3: breadth-depth frontiers, price-vs-B curves and the infeasible share, from the sweep outputs (no new solves).

For each board, rule and per-task ceiling B (the Brief's B on the board's scale; u = none is the scale maximum only):
the number of targets, the feasible share and its complement (the infeasible share), the median cost (depth) and the
median breadth over the feasible targets with 95% target-bootstrap intervals (tables.ci), and the breadth fraction
(breadth / m). Price-vs-B is the cost column against the ceiling; the breadth-depth frontier is breadth against cost
along the ceilings of one rule. Writes results/tables/T8_e3_frontiers.csv.

The medians in T8 are over the targets feasible at each ceiling, so they can differ across ceilings because the target
sets differ. T8b pairs the targets feasible at two ceilings (looser a, tighter b) and compares cost and breadth per target:
the share of targets with identical cost and breadth, and the largest cost difference. Writes
results/tables/T8b_e3_paired_ceilings.csv.
Run: python3 e3_frontiers.py
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tables import ci  # noqa: E402

RES = os.path.join(HERE, "results")
OUT = os.path.join(RES, "tables")
M = {"helm": 57, "ollb_main_top30": 6, "ollb_sub_benchmarks": 6, "ollb_sub_leaves": 37}


def load_boards():
    """Return {board: sweep rows} with columns rule, u, feasible, cost, breadth (cost and breadth as numbers)."""
    helm = pd.concat([pd.read_csv(os.path.join(RES, "helm_mmlu_sweep.csv"), dtype={"u": str}),
                      pd.read_csv(os.path.join(RES, "helm_plurality_sweep.csv"), dtype={"u": str})], ignore_index=True)
    ollb = pd.concat([pd.read_csv(os.path.join(RES, "ollb_m6_sweep.csv"), dtype={"u": str}),
                      pd.read_csv(os.path.join(RES, "ollb_plurality_sweep.csv"), dtype={"u": str})], ignore_index=True)
    sub = pd.concat([pd.read_csv(os.path.join(RES, "ollb_sub_sweep.csv"), dtype={"u": str}),
                     pd.read_csv(os.path.join(RES, "ollb_sub_sweep_milp.csv"), dtype={"u": str})], ignore_index=True)
    out = {"helm": helm, "ollb_main_top30": ollb}
    for b, name in [("benchmarks", "ollb_sub_benchmarks"), ("leaves", "ollb_sub_leaves")]:
        out[name] = sub[sub["board"] == b]
    return out


def u_order(u):
    return np.inf if u == "none" else -float(u)


def loose_first(u):
    return np.inf if u == "none" else float(u)


def numeric(df):
    df = df.copy()
    df["feasible"] = pd.to_numeric(df["feasible"])
    df["cost"] = pd.to_numeric(df["cost"], errors="coerce")
    df["breadth"] = pd.to_numeric(df["breadth"], errors="coerce")
    return df


def paired_ceilings(board, df):
    """Per rule and each pair of ceilings (looser a, tighter b), over the targets feasible at both."""
    rows = []
    for rule, sub in df.groupby("rule", sort=False):
        us = sorted(sub["u"].unique(), key=loose_first, reverse=True)
        for i, a in enumerate(us):
            for b in us[i + 1:]:
                A = sub[sub["u"] == a].set_index("target")
                B = sub[sub["u"] == b].set_index("target")
                both = A.index[(A["feasible"] == 1) & (B.reindex(A.index)["feasible"] == 1).values]
                if len(both) == 0:
                    continue
                ca, cb = A.loc[both, "cost"], B.loc[both, "cost"]
                ba, bb = A.loc[both, "breadth"], B.loc[both, "breadth"]
                rows.append({"board": board, "rule": rule, "u_looser": a, "u_tighter": b, "n_both": len(both),
                             "cost_identical_share": float(np.isclose(ca, cb, rtol=0, atol=1e-9).mean()),
                             "tighter_cost_higher_share": float((cb > ca + 1e-9).mean()),
                             "tighter_cost_lower_share": float((cb < ca - 1e-9).mean()),
                             "max_abs_cost_diff": float((ca - cb).abs().max()),
                             "breadth_identical_share": float((ba == bb).mean()),
                             "cost_median_looser": ca.median(), "cost_median_tighter": cb.median(),
                             "breadth_median_looser": ba.median(), "breadth_median_tighter": bb.median()})
    return rows


def main():
    os.makedirs(OUT, exist_ok=True)
    rows, paired = [], []
    for board, df in load_boards().items():
        df = numeric(df)
        paired += paired_ceilings(board, df)
        for (rule, u), sub in df.groupby(["rule", "u"], sort=False):
            feas = sub[sub["feasible"] == 1]
            clo, chi = ci(feas["cost"])
            blo, bhi = ci(feas["breadth"])
            rows.append({"board": board, "m": M[board], "rule": rule, "u": u, "targets": len(sub),
                         "feasible": len(feas), "infeasible_share": 1 - len(feas) / len(sub),
                         "cost_median": feas["cost"].median(), "cost_median_ci_lo": clo, "cost_median_ci_hi": chi,
                         "breadth_median": feas["breadth"].median(), "breadth_median_ci_lo": blo,
                         "breadth_median_ci_hi": bhi, "breadth_frac_median": feas["breadth"].median() / M[board],
                         "verified_all": bool((feas["verified"] == 1).all()) if len(feas) else None})
    t = pd.DataFrame(rows)
    t["_o"] = t["u"].map(u_order)
    t = t.sort_values(["board", "rule", "_o"]).drop(columns="_o")
    t.to_csv(os.path.join(OUT, "T8_e3_frontiers.csv"), index=False)
    p = pd.DataFrame(paired)
    p.to_csv(os.path.join(OUT, "T8b_e3_paired_ceilings.csv"), index=False)
    pd.set_option("display.width", 220)
    print(t[["board", "rule", "u", "targets", "feasible", "infeasible_share", "cost_median", "breadth_median",
             "breadth_frac_median"]].round(3).to_string(index=False))
    print(p[["board", "rule", "u_looser", "u_tighter", "n_both", "cost_identical_share", "max_abs_cost_diff",
             "breadth_identical_share"]].to_string(index=False))


if __name__ == "__main__":
    main()

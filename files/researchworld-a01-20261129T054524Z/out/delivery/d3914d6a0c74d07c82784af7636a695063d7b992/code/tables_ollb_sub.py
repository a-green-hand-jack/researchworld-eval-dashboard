"""T5: the granularity table (E2) on the Open LLM Leaderboard, the same models at m = 6 (benchmarks) and m = 37
(leaf sub-tasks). Reads results/ollb_sub_sweep.csv and results/ollb_sub_sweep_milp.csv (mean rank and plurality) and writes results/tables/T5_ollb_granularity.csv: per board,
rule and ceiling u (points), the feasible share of the top-30 targets, the median cost and breadth over feasible
targets with 95% percentile bootstrap intervals over targets (as in tables.py), and the cost per task (cost / m).
Run: python3 tables_ollb_sub.py
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tables import ci  # noqa: E402


def main():
    df = pd.concat([pd.read_csv(os.path.join(HERE, "results", f), dtype={"u": str})
                    for f in ["ollb_sub_sweep.csv", "ollb_sub_sweep_milp.csv"]], ignore_index=True)
    df["cost"] = pd.to_numeric(df["cost"], errors="coerce")
    df["breadth"] = pd.to_numeric(df["breadth"], errors="coerce")
    rows = []
    for (board, rule, u), sub in df.groupby(["board", "rule", "u"], sort=False):
        feas = sub[sub["feasible"] == 1]
        clo, chi = ci(feas["cost"])
        blo, bhi = ci(feas["breadth"])
        m = int(sub["m"].iloc[0])
        rows.append({"board": board, "m": m, "rule": rule, "u": u, "targets": len(sub), "feasible": len(feas),
                     "cost_median": feas["cost"].median(), "cost_median_ci_lo": clo, "cost_median_ci_hi": chi,
                     "cost_per_task_median": feas["cost"].median() / m,
                     "breadth_median": feas["breadth"].median(), "breadth_median_ci_lo": blo,
                     "breadth_median_ci_hi": bhi, "breadth_frac_median": feas["breadth"].median() / m,
                     "verified_all": bool((feas["verified"] == 1).all()) if len(feas) else True})
    out = pd.DataFrame(rows)
    path = os.path.join(HERE, "results", "tables", "T5_ollb_granularity.csv")
    out.to_csv(path, index=False)
    print("wrote", path, len(out), "rows")


if __name__ == "__main__":
    main()

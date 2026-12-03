"""E5 and E1 summary: the exact optimum against the naive developers (naive_developers.py).

Reads results/naive_<board>__<rule>.csv and writes results/tables/T9_naive_developers.csv: per board, rule and ceiling,
the feasible share of the optimum and of each naive developer, and for targets feasible under both the exact optimum and
a developer, the median cost ratio developer / optimum with a 95% bootstrap over targets (ci in tables.py). The targeting
multiplier is the uniform developer's cost over the optimum. Targets already first at zero cost are counted and left out
of the ratios. Writes results/naive_summary.txt.
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tables import ci  # noqa: E402

RES = os.path.join(HERE, "results")
OUT = os.path.join(RES, "tables")
ZERO = 1e-9


def ratio_row(board, rule, u, sub):
    rows = []
    both = sub.dropna(subset=["opt_cost"]).query("opt_feasible == 1")
    n_targets = len(sub)
    n_zero = int((both["opt_cost"] <= ZERO).sum())
    pos = both[both["opt_cost"] > ZERO]
    base = {"board": board, "rule": rule, "u": u, "targets": n_targets,
            "opt_feasible": int(sub["opt_feasible"].sum()), "already_first_at_zero": n_zero,
            "uni_feasible": int(sub["uni_feasible"].sum()), "hard_feasible": int(sub["hard_feasible"].sum()),
            "rand_feasible_share_mean": float(sub["rand_feasible_share"].mean())}
    for dev, col in [("uniform", "uni_cost"), ("hardest", "hard_cost"), ("random", "rand_cost_median")]:
        ok = pos[pos[col].notna()]
        r = ok[col] / ok["opt_cost"]
        lo, hi = ci(r)
        rows.append({**base, "developer": dev, "n_both": len(ok),
                     "opt_cost_median": float(pos["opt_cost"].median()) if len(pos) else np.nan,
                     "ratio_median": float(r.median()) if len(r) else np.nan,
                     "ratio_ci_lo": lo, "ratio_ci_hi": hi})
    return rows


def main():
    frames = []
    for path in sorted(glob.glob(os.path.join(RES, "naive_*__*.csv"))):
        frames.append(pd.read_csv(path))
    df = pd.concat(frames, ignore_index=True)
    for c in ["opt_cost", "uni_cost", "hard_cost", "rand_cost_median", "rand_feasible_share"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    rows = []
    for (board, rule, u), sub in df.groupby(["board", "rule", "u"], sort=False):
        rows += ratio_row(board, rule, str(u), sub)
    T9 = pd.DataFrame(rows)
    os.makedirs(OUT, exist_ok=True)
    T9.to_csv(os.path.join(OUT, "T9_naive_developers.csv"), index=False)
    # a naive plan is feasible for the same rule and caps, so the exact optimum can never cost more than it
    worse = 0
    for col in ["uni_cost", "hard_cost", "rand_cost_median"]:
        both = df.dropna(subset=["opt_cost", col])
        worse += int((both[col] < both["opt_cost"] - 1e-5).sum())  # 6-decimal output; bisection error is below 1e-6 on both scales
    unverified = int(((df["opt_feasible"] == 1) & (df["verified"] != 1)).sum())
    # a feasible naive plan is a feasible plan, so the exact solver must not report the target infeasible
    missed = int(((df["opt_feasible"] == 0) & ((df["uni_feasible"] == 1) | (df["hard_feasible"] == 1) |
                                                (df["rand_feasible_share"] > 0))).sum())
    lines = [f"checks: naive plan cheaper than the exact optimum (should be 0): {worse}; "
             f"optimal plans not verified by re-scoring (should be 0): {unverified}; "
             f"exact optimum infeasible where a naive plan is feasible (should be 0): {missed}"]
    for (board, rule), sub in T9[T9["developer"] == "uniform"].groupby(["board", "rule"], sort=False):
        lines.append(f"== {board}, {rule} (targets {int(sub['targets'].iloc[0])})")
        for _, x in sub.iterrows():
            lines.append(f"   u={x.u:>4s}: opt feasible {x.opt_feasible}, already first {x.already_first_at_zero}; "
                         f"uniform feasible {x.uni_feasible}, hardest {x.hard_feasible}; "
                         f"median cost ratio to optimum (uniform, hardest, random; n = {x.n_both}): "
                         + "; ".join(f"{d.developer} {d.ratio_median:.2f}" for d in
                                     T9[(T9.board == board) & (T9.rule == rule) & (T9.u == x.u)].itertuples())
                         )
    text = "\n".join(lines) + "\n"
    with open(os.path.join(RES, "naive_summary.txt"), "w") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()

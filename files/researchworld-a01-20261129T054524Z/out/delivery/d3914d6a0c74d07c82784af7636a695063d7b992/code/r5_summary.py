"""R5 summary: does the headline ordering of the rules survive the robustness units?

Reads results/r5_<board>_<unit>__<rule>.csv (written by r5_units.py, all four units). For each
board and unit: the median minimal boost B* per rule (with a 95% percentile bootstrap over targets, as in tables.py),
the median breadth and cost at B*, and, for every pair of rules, the share of targets where the first rule's B* is
lower (paired over targets feasible under both), with its bootstrap interval. The headline ordering of a board is the
order of the rules by median B* in the points unit. It survives a unit if the unit gives the same order of the
rules and the same side of 0.5 for every pair the points unit separates (share >= 0.8 or <= 0.2); otherwise the pair
is reported as unit-dependent. Writes results/tables/T6_r5_units.csv, results/tables/T7_r5_pairs.csv and
results/r5_summary.txt.
"""
import glob
import itertools
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tables import ci  # noqa: E402

RES = os.path.join(HERE, "results")
OUT = os.path.join(RES, "tables")
UNITS = ["points", "sigma", "headroom", "convex"]
BOARDS = ["helm", "ollb", "ollb_sub"]
TARGETS = {"helm": 79, "ollb": 30, "ollb_sub": 30}  # targets per board in r5_units.py (all HELM models; top-30 OLLB)


def load_unit(board, unit):
    """Every unit reads the R5 files of r5_units.py (the points unit included, so all rules and boards share one
    bisection with 24 steps; the stored B* files of bstar.py use 18 steps and agree with them to the 4th decimal).
    A file with fewer rows than the board has targets is still being written; it is skipped and named."""
    frames = []
    for p in sorted(glob.glob(os.path.join(RES, f"r5_{board}_{unit}__*.csv"))):
        df = pd.read_csv(p)
        if len(df) < TARGETS[board]:
            print(f"skipped incomplete {os.path.basename(p)}: {len(df)} of {TARGETS[board]} targets")
            continue
        frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def per_rule(board, unit, df, m):
    rows = []
    for rule, sub in df.groupby("rule", sort=False):
        b = pd.to_numeric(sub["bstar"], errors="coerce")
        lo, hi = ci(b)
        rows.append({"board": board, "unit": unit, "rule": rule, "targets": len(sub),
                     "bstar_finite": int(b.notna().sum()), "bstar_median": b.median(),
                     "bstar_median_ci_lo": lo, "bstar_median_ci_hi": hi,
                     "breadth_at_bstar_median": pd.to_numeric(sub["breadth_at_bstar"], errors="coerce").median(),
                     "breadth_frac_at_bstar_median": pd.to_numeric(sub["breadth_at_bstar"], errors="coerce").median() / m,
                     "cost_at_bstar_median": pd.to_numeric(sub["cost_at_bstar"], errors="coerce").median()})
    return rows


def pairs(board, unit, df):
    piv = df.assign(b=pd.to_numeric(df["bstar"], errors="coerce")).pivot_table(
        index="target", columns="rule", values="b", aggfunc="first")
    rows = []
    for a, b_ in itertools.permutations(piv.columns, 2):
        both = piv[[a, b_]].dropna()
        if len(both) == 0:
            continue
        fa = (both[a] < both[b_]).astype(float)
        lo, hi = ci(fa, stat=np.mean)
        rows.append({"board": board, "unit": unit, "A": a, "B": b_, "n_both": len(both),
                     "share_A_lower_bstar": float(fa.mean()), "ci_lo": lo, "ci_hi": hi})
    return rows


def side(share):
    return "A" if share >= 0.8 else ("B" if share <= 0.2 else "-")


def main():
    os.makedirs(OUT, exist_ok=True)
    m_of = {"helm": 57, "ollb": 6, "ollb_sub": 37}
    per_rows, pair_rows = [], []
    for board in BOARDS:
        for unit in UNITS:
            if not glob.glob(os.path.join(RES, f"r5_{board}_{unit}__*.csv")):
                continue
            df = load_unit(board, unit)
            if df.empty:
                continue
            per_rows += per_rule(board, unit, df, m_of[board])
            pair_rows += pairs(board, unit, df)
    T6 = pd.DataFrame(per_rows)
    T7 = pd.DataFrame(pair_rows)
    T6.to_csv(os.path.join(OUT, "T6_r5_units.csv"), index=False)
    T7.to_csv(os.path.join(OUT, "T7_r5_pairs.csv"), index=False)

    lines = []
    for board in BOARDS:
        sub = T6[T6["board"] == board]
        if sub.empty:
            continue
        pts = sub[sub["unit"] == "points"].sort_values("bstar_median")
        order = list(pts["rule"])
        lines.append(f"== {board}: points order by median B* (fastest first): {' < '.join(order)}")
        for unit in UNITS:
            u = sub[sub["unit"] == unit]
            if u.empty:
                continue
            ordu = list(u.sort_values("bstar_median")["rule"])
            lines.append(f"  {unit:9s} median B* order: {' < '.join(ordu)}   "
                         f"same as points: {ordu == order}")
            for r in order:
                if (u["rule"] == r).sum() == 0:
                    lines.append(f"      {r:10s} not in this unit's output")
                    continue
                x = u[u["rule"] == r].iloc[0]
                lines.append(f"      {r:10s} B* {x.bstar_median:.4g} [{x.bstar_median_ci_lo:.4g},{x.bstar_median_ci_hi:.4g}]"
                             f"  breadth/m {x.breadth_frac_at_bstar_median:.3f}  n={x.bstar_finite}/{x.targets}")
        # pairwise: which pairs the points unit separates, and whether each unit keeps that side
        pp = T7[(T7["board"] == board) & (T7["unit"] == "points") & (T7["A"] < T7["B"])]
        lines.append("  pairs separated in points (share of targets with A's B* lower >= 0.8 or <= 0.2):")
        for _, p in pp.iterrows():
            s0 = side(p.share_A_lower_bstar)
            if s0 == "-":
                continue
            who = p.A if s0 == "A" else p.B
            other = p.B if s0 == "A" else p.A
            # shares are reported as the share of targets where `who` has the lower B*
            share_who = lambda s: s if who == p.A else 1.0 - s  # noqa: E731
            kept = []
            for unit in UNITS[1:]:
                q = T7[(T7["board"] == board) & (T7["unit"] == unit) & (T7["A"] == p.A) & (T7["B"] == p.B)]
                if q.empty:
                    kept.append(f"{unit}: not run")
                    continue
                q = q.iloc[0]
                kept.append(f"{unit}: {share_who(q.share_A_lower_bstar):.2f} "
                            f"{'kept' if side(q.share_A_lower_bstar) == s0 else 'NOT kept'}")
            lines.append(f"    {who} has lower B* than {other} for {share_who(p.share_A_lower_bstar):.2f} "
                         f"of targets (n={p.n_both}); " + "; ".join(kept))
    text = "\n".join(lines) + "\n"
    with open(os.path.join(RES, "r5_summary.txt"), "w") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()

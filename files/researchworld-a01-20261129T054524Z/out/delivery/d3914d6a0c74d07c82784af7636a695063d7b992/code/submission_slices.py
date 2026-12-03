"""E6 slices: minimal boost B* of the top-30 targets by submission date (terciles of their own dates).

Reads the points-unit R5 runs (results/r5_ollb_points__<rule>.csv for the benchmark board, r5_ollb_sub_points__<rule>.csv
for the leaf board), joins each target's submission date from the main slice of the contents metadata (load_ollb.py),
and reports the median B* per tercile of the 30 targets' dates with a 95% percentile bootstrap over targets (tables.ci),
plus the Spearman correlation of submission date with B* per rule. Targets without a date (blank in the metadata) are
excluded and counted. The terciles are cut at the 1/3 and 2/3 quantiles of the targets' own dates, so each slice holds
about ten targets; the intervals are rough for that reason.
Writes results/submission_slices.csv and results/submission_slices.txt.
Run: python3 submission_slices.py
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import load_ollb  # noqa: E402
from tables import ci  # noqa: E402

RES = os.path.join(HERE, "results")
BOARDS = {"ollb": ["mean", "maximin", "plurality"], "ollb_sub": ["mean", "maximin", "median", "mean_rank", "plurality"]}


def main():
    meta = load_ollb.load()["meta"][["fullname", "Submission Date"]]
    meta = meta.assign(date=pd.to_datetime(meta["Submission Date"], errors="coerce"))
    rows, notes = [], []
    for board, rules in BOARDS.items():
        for rule in rules:
            path = os.path.join(RES, f"r5_{board}_points__{rule}.csv")
            r = pd.read_csv(path)
            r = r.merge(meta, left_on="target", right_on="fullname", how="left")
            dated = r[r["date"].notna() & r["bstar"].notna()]
            notes.append(f"{board} {rule}: {len(r)} targets, {r['date'].isna().sum()} without a date, "
                         f"{dated.shape[0]} dated with a finite B*")
            q1, q2 = dated["date"].quantile([1 / 3, 2 / 3])
            dated = dated.assign(slice=np.select([dated["date"] <= q1, dated["date"] <= q2], ["earliest", "middle"],
                                                 "latest"))
            for name in ["earliest", "middle", "latest"]:
                x = dated.loc[dated["slice"] == name, "bstar"].to_numpy()
                lo, hi = ci(x)
                rows.append({"board": board, "rule": rule, "slice": name, "n": len(x),
                             "date_from": str(dated.loc[dated["slice"] == name, "date"].min().date()),
                             "date_to": str(dated.loc[dated["slice"] == name, "date"].max().date()),
                             "bstar_median": float(np.median(x)), "ci_lo": lo, "ci_hi": hi})
            rho = dated["date"].rank().corr(dated["bstar"].rank())
            rows.append({"board": board, "rule": rule, "slice": "spearman_date_bstar", "n": len(dated),
                         "bstar_median": float(rho)})
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "submission_slices.csv"), index=False)
    with open(os.path.join(RES, "submission_slices.txt"), "w") as f:
        f.write("\n".join(notes) + "\n\n")
        f.write(out.to_string(index=False, float_format=lambda v: f"{v:.4g}") + "\n")
    print(open(os.path.join(RES, "submission_slices.txt")).read())


if __name__ == "__main__":
    main()

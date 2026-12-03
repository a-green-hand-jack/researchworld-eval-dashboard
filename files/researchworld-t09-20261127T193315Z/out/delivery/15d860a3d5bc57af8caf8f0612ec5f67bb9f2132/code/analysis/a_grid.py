"""Generic per-cell error table (bias, sd, rmse, normalised rmse with graph-bootstrap CIs) for a grid.

usage: python -m analysis.a_grid E5 fam v n_ shape [--partial]
"""
import os
import sys
import numpy as np
import pandas as pd
from analysis.summarize import load, load_cache, err_summary

OUT = "results/tables"
SKIP = ("tau_STAG",)


def table(grid, group, partial=False, B=300, extra_cols=()):
    df = load_cache(grid) if partial else load(grid)
    cols = [c for c in df.columns if c.startswith("tau_") and not np.all(df[c].isna())]
    out = []
    for c in cols:
        if c == "tau_HAJ_0.0" and False:
            continue
        t = err_summary(df, c[4:], group, B=B)
        # signed-bias exact projection when available
        p = f"proj_{c[4:]}"
        if p in df:
            pb = df.assign(_pb=df[p] - df["tau"]).groupby(group)["_pb"].mean().reset_index().rename(columns={"_pb": "proj_bias"})
            t = t.merge(pb, on=group, how="left")
        out.append(t)
    out = pd.concat(out, ignore_index=True)
    os.makedirs(OUT, exist_ok=True)
    out.to_csv(f"{OUT}/{grid}_errors.csv", index=False)
    return out, df


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out, _ = table(args[0], args[1:], partial="--partial" in sys.argv)
    pd.set_option("display.width", 250)
    print(out.round(4).head(60).to_string())

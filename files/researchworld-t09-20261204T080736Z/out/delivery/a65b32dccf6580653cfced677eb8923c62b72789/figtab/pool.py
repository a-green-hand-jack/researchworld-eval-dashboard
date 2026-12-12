"""Pooling of per-instance summary rows (one row per graph instance x cell) to one row per cell."""
import numpy as np
import pandas as pd


def need(d, cols, src):
    miss = [c for c in cols if c not in d.columns]
    if miss:
        raise SystemExit(f"{src}: missing columns {miss}")


def complete(d, cols, src):
    """Fail (never fill) when a row that is plotted has a missing value."""
    bad = d[cols].isna().any(axis=1)
    if bad.any():
        raise SystemExit(f"{src}: {int(bad.sum())} rows with missing values in the columns used")


def instances(d, keys, bias="bias", exact="exact_bias", se="bias_se", extra=()):
    """Mean over graph instances of bias and exact limit; SE of the mean from the per-instance MC SEs
    (instances independent); R and k are the replications per instance and the number of instances."""
    d = d.copy()
    d["_se2"] = d[se] ** 2
    g = d.groupby(keys)
    out = g.agg(bias=(bias, "mean"), exact=(exact, "mean"), k=(bias, "size"), R=("R", "min"),
                se2=("_se2", "sum"), **{c: (c, "mean") for c in extra}).reset_index()
    out["bias_se"] = np.sqrt(out.se2) / out.k
    return out.drop(columns="se2")

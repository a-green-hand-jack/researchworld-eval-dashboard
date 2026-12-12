"""Cluster-scale sweep (H5): error, undefined share and tails by graph, cluster scale and estimator, from the raw rows.

Usage: python3 scripts/scale_check.py RESULTS_DIR > RESULTS_DIR/scale_check.txt
Reads RESULTS_DIR/scale/*.csv.gz (run_grid.py --suite scale) and RESULTS_DIR/cells.csv (analyze.py) for rho and d_eff.
Undefined draws (a cluster draw with no treated or no control unit, so the fit is not defined) are excluded from the
errors and counted: the RMSE of a cell is over its defined draws only. H5 asks whether the RMSE is U-shaped in the
cluster scale; a curve is called U-shaped here when its minimum is at an interior scale and both ends are higher.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

SCALES = ["s5", "s20", "s50", "s200", "s500"]
METHODS = ["DM", "REG-A", "REG-L", "REG-O", "REG-Q"]


def load_scale(results_dir):
    frames = [pd.read_csv(f) for f in sorted((Path(results_dir) / "scale").glob("*.csv.gz"))]
    df = pd.concat(frames, ignore_index=True)
    df = df[df.method.isin(METHODS)].copy()
    df["err"] = df["est"] - df["truth"]
    return df


def u_shaped(curve):
    """Interior minimum with both end points above it, on the scales in SCALES order."""
    values = np.asarray(curve, dtype=float)
    if not np.all(np.isfinite(values)):
        return False
    k = int(np.argmin(values))
    return 0 < k < len(values) - 1


def main(results_dir):
    df = load_scale(results_dir)
    cells = pd.read_csv(Path(results_dir) / "cells.csv")
    cells = cells[cells.suite == "scale"]
    graphs = sorted(df.graph.unique())
    print("H5: cluster-scale sweep (cluster design, p = 0.5, gamma = 1, sigma = 1; Bernoulli is not used here)")
    print("rho = within-cluster neighbour share, d_eff = 1 / (rho + (1 - rho) / d); undef = share of draws with an")
    print("undefined fit (excluded from every error metric).\n")

    # Structure of the clustering per graph and scale.
    print("## Clustering by graph and scale")
    print(cells.groupby(["graph", "cluster_set"]).agg(rho=("rho_within", "first"), d_eff=("d_eff", "first"),
                                                       d_mean=("d_mean", "first"), n_eff=("n_eff", "first"))
          .reindex(pd.MultiIndex.from_product([graphs, SCALES], names=["graph", "cluster_set"])).round(3).to_string())
    print()

    # Undefined share and error metrics, averaged over the six mechanisms, per estimator.
    print("## Undefined share (share of draws with no defined estimate), by graph, scale and estimator")
    und = df.assign(undef=~np.isfinite(df.est)).groupby(["graph", "cluster_set", "method"]).undef.mean().unstack("method")
    print(und.reindex(pd.MultiIndex.from_product([graphs, SCALES], names=["graph", "cluster_set"]))[METHODS]
          .round(3).to_string())
    print()

    print("## Normalised RMSE (RMSE over defined draws / (|tau| + |gamma|)), mean and max over the six mechanisms")
    ok = df[np.isfinite(df.err)]
    nrmse = ok.groupby(["graph", "mech", "cluster_set", "method"]).err.apply(
        lambda e: np.sqrt(np.mean(e ** 2))).rename("rmse").reset_index()
    scale = df.assign(scale=df.truth.abs() + 1.0).groupby(["graph", "mech"]).scale.first().reset_index()
    nrmse = nrmse.merge(scale, on=["graph", "mech"])
    nrmse["nrmse"] = nrmse.rmse / nrmse.scale
    mean = nrmse.groupby(["graph", "cluster_set", "method"]).nrmse.mean().unstack("method")
    mx = nrmse.groupby(["graph", "cluster_set", "method"]).nrmse.max().unstack("method")
    idx = pd.MultiIndex.from_product([graphs, SCALES], names=["graph", "cluster_set"])
    print("mean over mechanisms")
    print(mean.reindex(idx)[METHODS].round(3).to_string())
    print("max over mechanisms")
    print(mx.reindex(idx)[METHODS].round(3).to_string())
    print()

    print("## U-shape test on the mean normalised RMSE over mechanisms (H5)")
    for g in graphs:
        for m in METHODS:
            curve = mean.loc[g].reindex(SCALES)[m].to_numpy() if g in mean.index.get_level_values(0) else []
            if len(curve) == 0:
                continue
            verdict = "U-shaped" if u_shaped(curve) else "not U-shaped"
            print(f"{g:10s} {m:7s} min at {SCALES[int(np.nanargmin(curve))]:5s} {verdict}")
    print()

    # Tails: REG-A and REG-O errors on the defined draws, by graph, scale and mechanism.
    print("## Tails: median |error| and 95th percentile |error|, REG-A and REG-O, mean over mechanisms")
    ab = ok.assign(abs_err=ok.err.abs())
    tails = ab[ab.method.isin(["REG-A", "REG-O"])].groupby(["graph", "cluster_set", "method", "mech"]).abs_err.agg(
        median="median", q95=lambda a: np.quantile(a, 0.95), max="max").groupby(["graph", "cluster_set", "method"]).mean()
    print(tails.unstack("method").reindex(idx).round(3).to_string())
    print()

    print("## Coverage of the HC1 interval (95%) on defined draws, mean over mechanisms")
    cov = cells.pivot_table(index=["graph", "cluster_set"], columns="method", values="coverage95", aggfunc="mean")
    print(cov.reindex(idx)[[m for m in METHODS if m in cov.columns]].round(3).to_string())


if __name__ == "__main__":
    main(sys.argv[1])

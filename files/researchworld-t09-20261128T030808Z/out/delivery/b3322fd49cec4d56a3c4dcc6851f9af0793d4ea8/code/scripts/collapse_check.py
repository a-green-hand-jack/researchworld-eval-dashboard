"""Collapse of the REG-A projection bias onto the Bernoulli exposure degree (H1', pre-registration rev. 7).

Usage: python3 scripts/collapse_check.py PROJECTION_DIR GRAPHS_DIR

For a Bernoulli design the pooled variance of the exposure is p(1 - p) * mean_i(1 / d_i), so the variable that sets
the exposure spread is the harmonic-mean degree d_h = 1 / mean_i(1 / d_i), not the mean degree d. Z0 = Z1 = sqrt(d_h)
at p = 1/2 (analyze.py uses d_eff = d for Bernoulli cells). This script reports the noise-free REG-A projection bias
(the design mean of the estimate minus the GATE, 1000 replications) on the degree graphs at p = 1/2, gamma = 1, and
tests two collapse variables: the mean degree d and the harmonic-mean degree d_h. The rr curve is interpolated linearly
in 1 / d_h, since the bias has the form a + b / d on the equilibrium and two-hop mechanisms.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp

MECHS = ("equilibrium", "two_hop", "saturating", "sigmoid")
DEGREE_GRAPHS = ("rr_d3_n2000", "rr_d4_n2000", "rr_d5_n2000", "er_d5_n2000", "rr_d10_n2000", "er_d10_n2000",
                 "rr_d20_n2000", "er_d20_n2000", "rr_d40_n2000", "er_d40_n2000", "rr_d80_n2000", "er_d80_n2000")


def degree_stats(graphs_dir, graph):
    A = sp.load_npz(f"{graphs_dir}/{graph}_A.npz").tocsr()
    deg = np.asarray(A.sum(axis=1)).ravel()
    return dict(d_mean=deg.mean(), d_h=1 / np.mean(1 / deg))


def projection_bias(proj_dir, graph):
    """Noise-free REG-A bias at p = 0.5, gamma = 1 (Bernoulli): mean of the estimate minus the GATE, with its MC SE."""
    df = pd.read_csv(f"{proj_dir}/projection_{graph}.csv.gz")
    df = df[(df.method == "REG-A") & (df.p == 0.5) & (df.gamma == 1.0) & (df.design == "bernoulli")]
    out = {}
    for mech, g in df.groupby("mech"):
        err = g.est - g.truth
        out[mech] = (err.mean(), err.std(ddof=1) / np.sqrt(len(err)))
    return out


def rr_at(rr_points, mech, d_h):
    """Linear interpolation of the rr bias in 1 / d_h, NaN outside the rr grid (no extrapolation)."""
    xs = np.array([1 / d for d in sorted(rr_points)])
    ys = np.array([rr_points[d][mech][0] for d in sorted(rr_points)])
    x = 1 / d_h
    if x < xs.min() or x > xs.max():
        return np.nan
    return float(np.interp(x, xs[::-1], ys[::-1]))


def main(proj_dir, graphs_dir):
    stats, bias = {}, {}
    for graph in DEGREE_GRAPHS:
        stats[graph] = degree_stats(graphs_dir, graph)
        bias[graph] = projection_bias(proj_dir, graph)
    rows = []
    for graph in DEGREE_GRAPHS:
        if not graph.startswith("er"):
            continue
        rr_points = {stats[g]["d_h"]: bias[g] for g in DEGREE_GRAPHS if g.startswith("rr_d") and g.endswith("n2000")}
        for mech in MECHS:
            b, se = bias[graph][mech]
            rows.append(dict(graph=graph, mech=mech, d_mean=stats[graph]["d_mean"], d_h=stats[graph]["d_h"],
                             bias_er=b, mcse=se, bias_rr_at_d=rr_at(rr_points, mech, stats[graph]["d_mean"]),
                             bias_rr_at_dh=rr_at(rr_points, mech, stats[graph]["d_h"])))
    out = pd.DataFrame(rows)
    out["gap_at_d"] = out.bias_er - out.bias_rr_at_d
    out["gap_at_dh"] = out.bias_er - out.bias_rr_at_dh
    pd.set_option("display.width", 250)
    print("Degree statistics (realised graphs):")
    print(pd.DataFrame(stats).T.round(3).to_string())
    print("\nREG-A projection bias at p = 0.5, gamma = 1, Bernoulli, and the er - rr gap at matched d and at matched d_h:")
    print(out.round(4).to_string(index=False))
    print("\nMC SE of the noise-free bias: max", round(float(out.mcse.max()), 5))
    # One curve in d_h across both families: bias = a + b / d_h, residuals over every degree graph with n = 2000
    print("\nFit bias = a + b / d_h over all rr and er graphs (n = 2000), per mechanism:")
    for mech in MECHS:
        pts = [(stats[g]["d_h"], bias[g][mech][0]) for g in DEGREE_GRAPHS]
        x = np.array([1 / d for d, _ in pts])
        y = np.array([b for _, b in pts])
        X = np.column_stack([np.ones(len(x)), x])
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ coef
        print(f"  {mech:12s} a {coef[0]:+.4f} b {coef[1]:+.4f} max |resid| {np.abs(resid).max():.4f}")
    # Exploratory, not pre-registered: the same fit in the mean degree d, to see which variable the bias follows
    print("\nExploratory (not pre-registered): the same fit in 1 / d_mean, per mechanism:")
    for mech in MECHS:
        pts = [(stats[g]["d_mean"], bias[g][mech][0]) for g in DEGREE_GRAPHS]
        x = np.array([1 / d for d, _ in pts])
        y = np.array([b for _, b in pts])
        X = np.column_stack([np.ones(len(x)), x])
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ coef
        print(f"  {mech:12s} a {coef[0]:+.4f} b {coef[1]:+.4f} max |resid| {np.abs(resid).max():.4f}")
    return out


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

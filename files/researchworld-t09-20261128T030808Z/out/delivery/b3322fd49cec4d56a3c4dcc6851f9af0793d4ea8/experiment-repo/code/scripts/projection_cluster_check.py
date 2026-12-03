"""Saturating-bias test on cluster designs (idea-repo request experiment-repo#6, item 2 of the rev. 7 follow-up).

Usage: python3 scripts/projection_cluster_check.py PROJECTION_CLUSTER_DIR GRAPHS_DIR

The noise-free REG-A projection bias of each degree graph under cluster-randomised assignment (base Louvain clusters,
p = 1/2, gamma = 1, sigma = 0, 1000 replications). It asks the questions of the Bernoulli check in collapse_check.py on
the cluster design, where the exposure spread is wider: is |bias| monotone in d, does the bias follow a + b / d, and
does the er - rr gap close at matched mean degree. Exploratory: not pre-registered, reported as such.
"""

import sys

import numpy as np
import pandas as pd
import scipy.sparse as sp

MECHS = ("equilibrium", "two_hop", "saturating", "sigmoid")
RR = ("rr_d5_n2000", "rr_d10_n2000", "rr_d20_n2000", "rr_d40_n2000", "rr_d80_n2000")
ER = ("er_d5_n2000", "er_d10_n2000", "er_d20_n2000", "er_d40_n2000", "er_d80_n2000")


def degree_mean(graphs_dir, graph):
    A = sp.load_npz(f"{graphs_dir}/{graph}_A.npz").tocsr()
    return float(np.asarray(A.sum(axis=1)).ravel().mean())


def projection_bias(proj_dir, graph):
    """Noise-free REG-A bias under cluster assignment at p = 0.5, gamma = 1, base clusters: mean minus truth, with MC SE."""
    df = pd.read_csv(f"{proj_dir}/projection_cluster_{graph}.csv.gz")
    df = df[(df.method == "REG-A") & (df.p == 0.5) & (df.gamma == 1.0) & (df.design == "cluster")
            & (df.cluster_set == "base")]
    out = {}
    for mech, g in df.groupby("mech"):
        err = g.est - g.truth
        out[mech] = (err.mean(), err.std(ddof=1) / np.sqrt(len(err)))
    return out


def rr_at(points, mech, d):
    """Linear interpolation of the rr bias in 1 / d at the realised mean degree d, NaN outside the rr grid."""
    xs = np.array([1 / v for v in sorted(points)])
    ys = np.array([points[v][mech][0] for v in sorted(points)])
    x = 1 / d
    if x < xs.min() or x > xs.max():
        return np.nan
    return float(np.interp(x, xs[::-1], ys[::-1]))


def main(proj_dir, graphs_dir):
    degs = {g: degree_mean(graphs_dir, g) for g in RR + ER}
    bias = {g: projection_bias(proj_dir, g) for g in RR + ER}
    rr_points = {degs[g]: bias[g] for g in RR}
    rows = []
    for graph in ER:
        for mech in MECHS:
            b, se = bias[graph][mech]
            rows.append(dict(graph=graph, mech=mech, d_mean=degs[graph], bias_er=b, mcse=se,
                             bias_rr_at_d=rr_at(rr_points, mech, degs[graph])))
    out = pd.DataFrame(rows)
    out["gap"] = out.bias_er - out.bias_rr_at_d
    pd.set_option("display.width", 250)
    print("REG-A projection bias, cluster design (base clusters), p = 0.5, gamma = 1, 1000 reps:")
    print(pd.DataFrame({g: {"d_mean": degs[g], **{m: bias[g][m][0] for m in MECHS}} for g in RR + ER}).T
          .round(4).to_string())
    print("\nMC SE of the noise-free bias: max", round(max(se for g in RR + ER for _, se in bias[g].values()), 5))
    print("\nEr - rr gap at matched realised mean degree (rr interpolated in 1/d):")
    print(out.round(4).to_string(index=False))
    print("\nMonotone in d (|bias| non-decreasing with d), rr and er:")
    for fam, grid in (("rr", RR), ("er", ER)):
        for mech in MECHS:
            mags = [abs(bias[g][mech][0]) for g in sorted(grid, key=lambda g: degs[g])]
            mono = all(a <= b for a, b in zip(mags, mags[1:]))
            print(f"  {fam} {mech:12s} {'yes' if mono else 'no'}")
    print("\nFit bias = a + b / d over all rr and er graphs (n = 2000), per mechanism:")
    for mech in MECHS:
        pts = [(degs[g], bias[g][mech][0]) for g in RR + ER]
        x = np.array([1 / d for d, _ in pts])
        y = np.array([b for _, b in pts])
        X = np.column_stack([np.ones(len(x)), x])
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ coef
        print(f"  {mech:12s} a {coef[0]:+.4f} b {coef[1]:+.4f} max |resid| {np.abs(resid).max():.4f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

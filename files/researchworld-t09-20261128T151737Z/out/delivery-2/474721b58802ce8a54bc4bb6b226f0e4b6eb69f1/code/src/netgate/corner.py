"""H9'' (Brief rev. 8): corner mass and cluster purity of a design on a graph, from the graph and the clusters only (no outcome, no estimator).

  rho    = E over the design of the share of units whose realised neighbour fraction g_i = (W z)_i is within `tol` (= 0.1) of their own arm z_i:
           rho = E[ mean_i 1{ |g_i - z_i| <= tol } ]   (Monte Carlo over `R` assignment draws and the graph draws of the cell)
  purity = within-cluster edge share = 1 - cut fraction (Louvain clusters of the design; Bernoulli has singleton clusters: purity undefined, reported NaN)
  K      = number of clusters of the design.
Usage: python -m netgate.corner SUITE [SUITE ...]   (writes results/tables/corner_mass_<suite>.csv, one row per cell)."""
from __future__ import annotations
import os, sys
import numpy as np
import pandas as pd
import scipy.sparse as sp
from . import graphs, designs, suites

OUT = os.path.join(os.path.dirname(__file__), "..", "..", "results", "tables")


def build_design(gspec, des_spec, seed, gi):
    """Graph and design of graph draw gi of a cell, built exactly as run.build does (same graph seed, same Louvain seed), without the outcome model."""
    gseed = seed * 1000 + gi
    g = graphs.make(gspec, gseed)
    t = des_spec["type"]
    if t == "bern":
        des = designs.bernoulli(g.n, des_spec["p"])
    elif t == "gcr":
        des = designs.gcr(g, des_spec["p"], des_spec.get("res", 1.0), seed=gseed)
    elif t == "cbern":
        des = designs.cluster_p(g, des_spec["a"], des_spec["b"], des_spec.get("res", 1.0), seed=gseed)
    elif t == "ctwo":
        des = designs.cluster_p2(g, des_spec["a"], des_spec["b"], des_spec.get("res", 1.0), seed=gseed)
    else:
        raise ValueError(des_spec)
    return g, des


def corner_mass(g, des, R=200, tol=0.1, seed=0):
    """(rho, MC s.e. over draws) of a design on a graph."""
    W = sp.diags(1.0 / g.deg) @ g.A
    rng = np.random.default_rng(seed)
    v = np.empty(R)
    for r in range(R):
        z = des.draw(rng)
        v[r] = np.mean(np.abs(W @ z - z) <= tol + 1e-12)
    return float(v.mean()), float(v.std(ddof=1) / np.sqrt(R))


def cell_row(spec, R=200):
    ng = spec.get("ngraphs", 1)
    rho, se, pur, K, mx = [], [], [], [], []
    for gi in range(ng):
        g, des = build_design(spec["graph"], spec["design"], spec.get("seed", 0), gi)
        r, s = corner_mass(g, des, R, seed=gi + 17)
        rho.append(r); se.append(s)
        K.append(des.K)
        pur.append(np.nan if des.K == g.n else 1.0 - designs.edge_cut_fraction(g.A, des.cl))
        mx.append(np.bincount(des.cl).max() / g.n)
    return dict(cell=spec["cell"], graph=spec["graph"], design=str(spec["design"]), ngraphs=ng, rho=np.mean(rho), rho_se=float(np.sqrt(np.mean(np.square(se)) / ng)),
                rho_gsd=float(np.std(rho, ddof=1)) if ng > 1 else np.nan, purity=np.nanmean(pur) if not np.all(np.isnan(pur)) else np.nan, K=np.mean(K),
                max_cluster_share=np.mean(mx))


def table(cells, R=200):
    """One row per cell; cells that share (graph, design, seed, ngraphs) are computed once."""
    cache, rows = {}, []
    for c in cells:
        key = (c["graph"], repr(c["design"]), c.get("seed", 0), c.get("ngraphs", 1))
        if key not in cache:
            cache[key] = cell_row(c, R)
        rows.append(dict(cache[key], cell=c["cell"]))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for s in sys.argv[1:]:
        t = table(suites.SUITES[s]())
        t.to_csv(os.path.join(OUT, f"corner_mass_{s}.csv"), index=False)
        print(s, len(t), "cells,", t.drop_duplicates(["graph", "design"]).shape[0], "distinct (graph, design)", flush=True)

"""Fig. 1: where the corners lie relative to the exposures a Bernoulli(p) design produces.

Simulated here (no results file): Erdos-Renyi graph, n nodes, mean degree low/high (isolates dropped); one
Bernoulli(p) assignment per panel; histograms of the exposure of every unit, fraction feature
(treated share of neighbours) and count feature (number of treated neighbours), against the value
the same feature takes at the corners (all treated: fraction 1 / count d_i; all control: 0).
Usage: python fig1_exposure.py OUTDIR [--n 3000 --p 0.5 --seed 1]
"""
import argparse
import json
import os
import sys

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import style


def exposures(d, n, p, rng):
    g = nx.fast_gnp_random_graph(n, d / (n - 1), seed=int(rng.integers(2**31)))
    a = nx.to_scipy_sparse_array(g, format="csr", dtype=float)
    deg = np.asarray(a.sum(1)).ravel()
    z = (rng.random(n) < p).astype(float)
    count = a @ z
    keep = deg > 0
    return deg[keep], count[keep], count[keep] / deg[keep]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("outdir")
    ap.add_argument("--n", type=int, default=3000)
    ap.add_argument("--p", type=float, default=0.5)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    style.apply()
    rng = np.random.default_rng(args.seed)
    ms = [6, 60]
    fig, axes = plt.subplots(2, 2, figsize=(style.width(), 3.3), constrained_layout=True)
    c = style.COLORS
    info = {}
    for j, m in enumerate(ms):
        deg, count, frac = exposures(m, args.n, args.p, rng)
        info[str(m)] = {"units_kept": int(len(deg)), "share_exposure_fraction_at_0_or_1": round(float(((frac == 0) | (frac == 1)).mean()), 4),
                        "fraction_min_max": [round(float(frac.min()), 3), round(float(frac.max()), 3)],
                        "fraction_5_95_percentile": [round(float(np.percentile(frac, 5)), 3), round(float(np.percentile(frac, 95)), 3)],
                        "count_median": float(np.median(count)), "degree_median": float(np.median(deg)),
                        "count_max": int(count.max()), "degree_min_max": [int(deg.min()), int(deg.max())]}
        ax = axes[0, j]
        ax.hist(frac, bins=np.linspace(-0.025, 1.025, 22), color=c["regression"], alpha=0.85, label="observed")
        for v in (0.0, 1.0):
            ax.axvline(v, color=c["dim"], lw=1.4)
        ax.set_xlim(-0.04, 1.04)
        ax.set_title(f"mean degree {m}")
        ax.set_xlabel("treated share of neighbours")
        if j == 0:
            ax.set_ylabel("units")
        ax = axes[1, j]
        top = int(deg.max()) + 1
        bins = np.arange(-0.5, top + 0.5, max(1, top // 40))
        ax.hist(count, bins=bins, color=c["regression"], alpha=0.85)
        ax.hist(deg, bins=bins, histtype="step", color=c["dim"], lw=1.4)
        ax.axvline(0, color=c["dim"], lw=1.4)
        ax.set_xlabel("treated neighbours (count)")
        if j == 0:
            ax.set_ylabel("units")
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    fig.legend(handles=[Patch(color=c["regression"], alpha=0.85, label=f"exposure under Bernoulli({args.p:g})"),
                               Line2D([], [], color=c["dim"], lw=1.4, label="value at the corners")],
                      loc="outside lower center", ncol=2)
    style.check_min_text(fig)
    os.makedirs(args.outdir, exist_ok=True)
    style.save(fig, os.path.join(args.outdir, "fig1_exposure.pdf"))
    with open(os.path.join(args.outdir, "fig1_exposure.json"), "w") as f:
        json.dump({"graph": "er", "n": args.n, "p": args.p, "design": "bernoulli", "form": "none (exposure only)",
                   "R": 1, "mean_degree": ms, "seed": args.seed, "estimators": [],
                   "note": "one simulated assignment per panel; isolates dropped; no outcomes, no result claim", "panels": info}, f, indent=1)
    print("wrote fig1_exposure.pdf")


if __name__ == "__main__":
    main()

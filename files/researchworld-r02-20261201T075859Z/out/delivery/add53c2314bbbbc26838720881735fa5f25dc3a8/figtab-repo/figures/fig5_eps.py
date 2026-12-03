"""Fig. 5 (claim C5): sensitivity to the zero-replacement constant eps, CIFAR-10H, ResNet-20.

(a) log-volume under Lebesgue measure, (b) worst-stratum coverage gap, against eps, for
scores fixed in advance (family representatives). Mean over splits with bootstrap 95 % CI
over splits (eps_sweep.csv; n_splits differs between eps while runs finish and is listed in
the sidecar). Marginal coverage stays in its band at every eps (reported in the sidecar).
(c) the same worst-stratum gap on the zero-heavy synthetic cells (multinomial counts, no oracle,
so gap only): per method, median over the cells of the per-cell mean gap with the interquartile
range over cells (sweep_eps_synth.csv).
Usage: python figures/fig5_eps.py RESULTS_DIR OUTDIR
"""
import sys
import numpy as np
import matplotlib.pyplot as plt
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import style, common

results, out = sys.argv[1], sys.argv[2]
style.apply(exact_width=True)
e = common.read(results, "eps_sweep.csv")
meth = common.read(results, "methods.csv").set_index("method")
sel = [("L2", "-"), ("ilrL2", "-"), ("dirL", "-"), ("lnL", "--"), ("ilrL2_n", "-")]
lab = {"L2": "L2", "ilrL2": "ILR-L2", "dirL": "Dirichlet-HPD", "lnL": "logistic-normal-HPD",
       "ilrL2_n": "ILR-L2, normalised"}
fig, axes = plt.subplots(1, 3, figsize=(style.WIDTH_FULL_IN, 2.3))
for ax, (v, ttl, yl) in zip(axes, [("logvolL", "(a) CIFAR-10H, size", "log-volume, Lebesgue (nats)"),
                                    ("worst_gap", "(b) CIFAR-10H, gap", "worst-stratum gap")]):
    for m, ls in sel:
        d = e[e.method == m].sort_values("eps")
        fam = meth.loc[m, "family"]
        mean = d["logvolL_mean_finite" if v == "logvolL" else "worst_gap_mean"].values
        lo = d[f"{v}_ci_lo"].values; hi = d[f"{v}_ci_hi"].values
        x = np.log10(d.eps.values)
        ax.fill_between(x, lo, hi, color=style.FAMILY[fam], alpha=0.15, lw=0)
        ax.plot(x, mean, ls, color=style.FAMILY[fam], marker=style.MARKER[fam], ms=3.6, label=lab[m])
    ax.set_xlabel(r"zero replacement $\log_{10}\varepsilon$")
    ax.set_ylabel(yl)
    ax.set_title(ttl, loc="left")
    ax.grid(True)
sw = common.read(results, "sweep_eps_synth.csv")
cx = axes[2]
for m, ls in sel:
    d = sw[sw.method == m]
    if d.empty:
        continue
    fam = meth.loc[m, "family"]
    g = d.groupby("eps").worst_gap_mean
    x = np.log10(g.median().index.values)
    cx.fill_between(x, g.quantile(0.25).values, g.quantile(0.75).values, color=style.FAMILY[fam], alpha=0.15, lw=0)
    cx.plot(x, g.median().values, ls, color=style.FAMILY[fam], marker=style.MARKER[fam], ms=3.6)
cx.set_xlabel(r"zero replacement $\log_{10}\varepsilon$")
cx.set_ylabel("worst-stratum gap")
cx.set_title("(c) zero-heavy synthetic, gap", loc="left")
cx.grid(True)
axes[0].legend(frameon=False, loc="lower right", handlelength=1.6, labelspacing=0.25)
fig.tight_layout(w_pad=1.0)
fig.savefig(f"{out}/fig5_eps.pdf")
sel_m = [m for m, _ in sel]
common.sidecar(f"{out}/fig5_eps", results, ["eps_sweep.csv", "sweep_eps_synth.csv", "methods.csv"],
               {"n_splits_by_eps": {str(k): int(v) for k, v in e.groupby("eps").n_splits.max().items()},
                "synthetic_cells": int(sw.dataset.nunique()), "synthetic_min_redraws": int(sw.n_redraws.min()),
                "coverage_range_over_plotted": [float(e[e.method.isin(sel_m)].coverage_mean.min()),
                                                float(e[e.method.isin(sel_m)].coverage_mean.max())]})

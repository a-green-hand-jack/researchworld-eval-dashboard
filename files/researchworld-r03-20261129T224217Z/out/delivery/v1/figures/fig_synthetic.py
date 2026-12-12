"""F3 (C2/C3, H5): closed-form predictions against measured error on synthetic factor models with known truth.
Reads synthetic.csv, synthetic_h5_summary.csv. Open markers = cells outside the pre-declared 10% tolerance."""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
import style, common

W, H = style.apply("full", aspect=0.42)
s = common.read("synthetic.csv")
h = common.read("synthetic_h5_summary.csv")
s = s[(s.rank_mode == "cv") & (~s.unequal_psi)]
h = h[(h.rank_mode == "cv") & (~h.includes_unequal_psi_cells)].set_index("prediction")
PRED = [("plugin", "(a) plug-in"), ("corr", "(b) finite-$M$"), ("trunc", "(c) truncated")]
SPEC = {"one": ("o", "one factor"), "block": ("s", "block"), "power": ("^", "power law")}
MCOL = {30: "#D55E00", 60: "#E69F00", 125: "#56B4E9", 500: "#0072B2"}
fig, axs = plt.subplots(1, 3, figsize=(W, H), sharex=True, sharey=True, gridspec_kw=dict(wspace=0.12))
lo, hi = s.measured_rmse.min() * 0.9, s.measured_rmse.max() * 1.05
for ax, (p, t) in zip(axs, PRED):
    for sp, (mk, _) in SPEC.items():
        for M, c in MCOL.items():
            d = s[(s.spectrum == sp) & (s.M == M)]
            ok = d[p + "_h5_pass"].astype(bool)
            ax.scatter(d.measured_rmse[ok], d[p + "_rmse"][ok], marker=mk, s=9, color=c, lw=0.4)
            ax.scatter(d.measured_rmse[~ok], d[p + "_rmse"][~ok], marker=mk, s=11, facecolor="none", edgecolor=c, lw=0.7)
    x = np.array([lo, hi]); ax.plot(x, x, color="k", lw=0.7)
    ax.fill_between(x, x * 0.9, x * 1.1, color="0.85", lw=0, zorder=0)
    ax.set_title(f"{t}\n{100*h.loc[p, 'frac_pass']:.0f}% of cells within 10%", loc="left", fontsize=8)
    ax.set_xlabel("measured RMSE")
axs[0].set_ylabel("predicted RMSE"); axs[0].set_xlim(lo, hi); axs[0].set_ylim(lo * 0.8, hi)
from matplotlib.lines import Line2D
hd = [Line2D([], [], marker="o", ls="", color=c, ms=3.5, label=f"$M$={M}") for M, c in MCOL.items()]
hd += [Line2D([], [], marker=mk, ls="", color="0.3", ms=3.5, label=n) for mk, n in SPEC.values()]
hd += [Line2D([], [], marker="o", ls="", mfc="none", color="0.3", ms=3.5, label="outside 10%")]
fig.legend(handles=hd, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.2), handletextpad=0.2, columnspacing=0.8, fontsize=7)
style.save(fig, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig_synthetic.pdf"))

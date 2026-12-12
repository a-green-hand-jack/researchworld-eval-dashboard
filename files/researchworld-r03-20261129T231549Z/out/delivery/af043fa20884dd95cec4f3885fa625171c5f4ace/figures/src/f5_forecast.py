"""F5: forecast against measured error of the least-squares fold-in on the real dense block, M = 30, 60, 94 history models.
Data: results/forecast_dense.csv. Random at k = 5 (a few ill-conditioned fits carry the squared error) is off scale and left out."""
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from style import setup, panel_label, FULL, SEL

RES, OUT = sys.argv[1], sys.argv[2]
f = pd.read_csv(f"{RES}/forecast_dense.csv")
SELS = ["random", "pivqr", "aopt"]
setup()
fig, axg = plt.subplots(2, 3, figsize=(FULL, 3.6), sharex=True, sharey="row", gridspec_kw=dict(wspace=0.07, hspace=0.12, height_ratios=[1.35, 1]))
axs = axg[0]
for ax, bx, M, lab in zip(axs, axg[1], [30, 60, 94], "abc"):
    d = f[f.M == M]
    fl = d[d.selector == "floor_ridge_all_others"].iloc[0]
    ax.axhspan(fl.measured_ci_lo, fl.measured_ci_hi, color="#999999", alpha=0.25, lw=0)
    ax.axhline(fl.measured_rmse, color="#555555", lw=0.8)
    for sel in SELS:
        s = d[(d.selector == sel) & (d.k != "median_gap")].copy()
        s["k"] = s.k.astype(int)
        s = s.sort_values("k")
        if sel == "random":
            s = s[s.k != 5]
        st = SEL[sel]
        ax.plot(s.k, s.measured_rmse, color=st["color"], ls="-", marker=st["marker"], ms=3.2, lw=1.0)
        ax.plot(s.k, s.forecast_rmse, color=st["color"], ls=(0, (3, 1.5)), lw=1.0)
        bx.plot(s.k, s.forecast_rmse / s.measured_rmse - 1, color=st["color"], marker=st["marker"], ms=3.2, lw=1.0)
    ax.set_xscale("log"); ks = [1, 2, 3, 5, 8, 12, 20]
    ax.set_xticks(ks); ax.set_xticklabels(ks); ax.minorticks_off()
    ax.set_xlim(0.8, 25); ax.set_ylim(0.3, 1.2)
    ax.set_title(f"$M={M}$", loc="center", fontsize=8, pad=2)
    panel_label(ax, f"({lab})")
    ax.text(0.03, fl.measured_ci_lo - 0.012, "floor", transform=ax.get_yaxis_transform(), fontsize=7.5, color="#444444", va="top")
    bx.axhspan(-0.2, 0.2, color="#999999", alpha=0.25, lw=0); bx.axhline(0, color="#555555", lw=0.6)
    bx.set_ylim(-0.45, 0.2); bx.set_xlabel("revealed tasks $k$")
axs[0].set_ylabel("RMSE (z-scale)"); axg[1][0].set_ylabel("forecast / measured $-1$")
h = [Line2D([], [], color=SEL[s]["color"], marker=SEL[s]["marker"], ms=3.2, lw=1.0, label=SEL[s]["label"]) for s in SELS]
h += [Line2D([], [], color="#444444", lw=1.0, label="measured"), Line2D([], [], color="#444444", lw=1.0, ls=(0, (3, 1.5)), label="forecast")]
fig.legend(handles=h, loc="lower center", ncol=5, bbox_to_anchor=(0.5, 0.95), columnspacing=1.2, handletextpad=0.4)
fig.savefig(OUT, bbox_inches="tight", pad_inches=0.02)

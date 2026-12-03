"""F4: leverage formula against simulation on the synthetic E1 grid, without and with the closed-form basis term B(M).
Data: results/e1_grid.csv (5,760 cells, synthetic). y = prediction / simulated error; x = M training rows."""
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from style import setup, panel_label, FULL, SEL

RES, OUT = sys.argv[1], sys.argv[2]
d = pd.read_csv(f"{RES}/e1_grid.csv")
assert len(d) == 5760
d["r0"] = d.formula / d.simulated
d["r1"] = d.formula_plus_closed / d.simulated
# the gap columns of the grid must be these ratios
assert np.allclose(np.abs(d.r0 - 1), d.gap_formula) and np.allclose(np.abs(d.r1 - 1), d.gap_closed)
Ms = sorted(d.M.unique())
xpos = {m: i for i, m in enumerate(Ms)}
rng = np.random.default_rng(0)
setup()
fig, axs = plt.subplots(1, 2, figsize=(FULL, 2.6), gridspec_kw=dict(wspace=0.22))
sels = ["random", "pivqr", "aopt"]
offs = {"random": -0.27, "pivqr": 0.0, "aopt": 0.27}
for ax, col, (LO, HI), tt, lab in zip(axs, ["r0", "r1"], [(0.1, 3.0), (0.6, 1.5)], ["leverage term only", "leverage term + closed-form $B(M)$"], "ab"):
    ax.axhspan(0.9, 1.1, color="#bbbbbb", alpha=0.5, lw=0, zorder=0)
    ax.axhline(1, color="black", lw=0.6)
    for s in sels:
        t = d[d.selector == s]
        x = t.M.map(xpos).values + offs[s] + rng.uniform(-0.1, 0.1, len(t))
        y = np.clip(t[col].values, LO, HI)
        ax.scatter(x, y, s=2.2, color=SEL[s]["color"], alpha=0.4, lw=0, marker="o", rasterized=False, label=SEL[s]["label"])
    for s in sels:  # share inside the +-10% band, per M and selector, printed for aopt/pivoted QR (the H5b selectors)
        pass
    ax.set_yscale("log"); ax.set_ylim(LO * 0.95, HI * 1.05)
    ax.set_xticks(range(len(Ms))); ax.set_xticklabels(Ms, fontsize=7)
    ax.set_xlabel("training rows $M$ fixing the basis")
    ax.set_title(tt, fontsize=8, pad=2)
    panel_label(ax, f"({lab})")
    ax.text(0.98, 0.30, "cells within 10%:", transform=ax.transAxes, ha="right", va="bottom", fontsize=7.5)
    for i, s_ in enumerate(["random", "pivqr", "aopt"]):
        share = 100 * (np.abs(d[d.selector == s_][col] - 1) <= 0.1).mean()
        ax.text(0.98, 0.22 - 0.08 * i, f"{SEL[s_]['label']} {share:.1f}%", transform=ax.transAxes, ha="right", va="bottom",
                fontsize=7.5, color=SEL[s_]["color"] if s_ != "random" else "black")
axs[0].set_ylabel("prediction / simulated error")
axs[0].set_yticks([0.1, 0.3, 1, 3]); axs[0].set_yticklabels(["0.1", "0.3", "1", "3"])
axs[0].yaxis.set_minor_formatter(plt.NullFormatter())
axs[1].set_yticks([0.6, 0.8, 1, 1.25, 1.5]); axs[1].set_yticklabels(["0.6", "0.8", "1", "1.25", "1.5"]); axs[1].yaxis.set_minor_formatter(plt.NullFormatter())
axs[1].set_ylabel("prediction / simulated error (zoomed)")
h, l = axs[0].get_legend_handles_labels()
fig.legend([plt.Line2D([], [], marker="o", ls="", ms=3.5, color=SEL[s]["color"]) for s in sels], [SEL[s]["label"] for s in sels],
           loc="upper center", ncol=3, bbox_to_anchor=(0.54, 1.0), handletextpad=0.2, columnspacing=1.5)
fig.subplots_adjust(left=0.095, right=0.995, bottom=0.18, top=0.80)
fig.savefig(OUT, bbox_inches=None)
print({c: [(s, round(100*float((np.abs(d[d.selector == s][c] - 1) <= .1).mean()), 1)) for s in sels] for c in ["r0", "r1"]})
print("clipped:", int(((d.r0 < .1) | (d.r0 > 3)).sum()), int(((d.r1 < .6) | (d.r1 > 1.5)).sum()))

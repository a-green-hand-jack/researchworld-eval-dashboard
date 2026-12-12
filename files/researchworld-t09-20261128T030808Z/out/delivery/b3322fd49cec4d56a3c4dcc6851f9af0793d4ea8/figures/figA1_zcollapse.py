"""Appendix Fig. A1 (negative result: the Z-collapse fails for curved responses on degree-heterogeneous graphs).

Projection suite (sigma = 0, so the bias is the noise-free projection bias), REG-A, p = 1/2, gamma = 1, all graphs
(n = 2000 / 4039 / 11586, d from 3 to 98). Rows: sigmoid and saturating response. Columns: the corner distance built from
the mean degree (Z = sqrt(d_eff (1-p)/p), cells.csv Z1) and from the harmonic-mean degree (same formula with d_h).
Graphs with a flat degree distribution (random-regular, ER, SBM, WS) fall on one curve in either column; ego-Facebook and
Stanford3 (and BA, in the right column) do not.
Input: results/cells.csv. Usage: python3 figA1_zcollapse.py [--out figA1_zcollapse.pdf]
"""
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator
import common, style

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="figA1_zcollapse.pdf")
ap.add_argument("--cells", default=None)
a = ap.parse_args()
style.apply()
O = style.OKABE
c = common.cells(a.cells)
df = common.select(c, suite="projection", method="REG-A", design="bernoulli", p=0.5, gamma=1.0, sigma=0)
df = df.copy()
df["Zh"] = np.sqrt(df.d_h * (1 - df.p) / df.p)


def fam(g):
    if g.startswith(("rr_", "er_")): return "rr, ER"
    if g.startswith("sbm"): return "SBM"
    return {"ws": "WS", "ba": "BA", "ego_facebook": "ego-Facebook", "stanford3": "Stanford3"}[g]


df["fam"] = df.graph.map(fam)
FAM = [("rr, ER", O["grey"], "o", 3.2), ("SBM", O["sky"], "s", 3.6), ("WS", O["green"], "D", 3.4),
       ("BA", O["blue"], "^", 4.4), ("ego-Facebook", O["red"], "*", 7.0), ("Stanford3", O["orange"], "X", 5.2)]
fig, axes = plt.subplots(2, 2, figsize=(style.FULL, 3.9), sharey="row", gridspec_kw={"hspace": 0.38, "wspace": 0.08})
for i, mech in enumerate(["sigmoid", "saturating"]):
    for j, (zc, zlab) in enumerate([("Z1", "$Z$ from mean degree $d$"), ("Zh", "$Z$ from harmonic-mean degree")]):
        ax = axes[i, j]
        s = df[df.mech == mech]
        for name, col, mk, ms in FAM:
            t = s[s.fam == name]
            ax.plot(t[zc], t.bias.abs(), ls="none", marker=mk, ms=ms, color=col, mec="k" if name == "rr, ER" else col, mew=0.3, alpha=0.9, label=name)
        ax.set_xscale("log"); ax.set_yscale("log")
        XT = [2, 3, 5, 9]
        ax.xaxis.set_major_locator(FixedLocator(XT)); ax.xaxis.set_major_formatter(FixedFormatter([str(t) for t in XT]))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.yaxis.set_minor_locator(NullLocator())
        if i == 0:
            ax.yaxis.set_major_locator(FixedLocator([0.3, 0.5, 1])); ax.yaxis.set_major_formatter(FixedFormatter(["0.3", "0.5", "1"]))
        else:
            ax.yaxis.set_major_locator(FixedLocator([0.04, 0.08, 0.16])); ax.yaxis.set_major_formatter(FixedFormatter(["0.04", "0.08", "0.16"]))
        ax.set_xlabel(zlab) if i == 1 else None
        ax.set_title(f"({'abcd'[2 * i + j]}) {mech}", loc="left", fontsize=8)
    axes[i, 0].set_ylabel("|projection bias|")
    axes[i, 1].tick_params(labelleft=False)
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 0.995), ncol=6, fontsize=7, handlelength=1.0, columnspacing=0.8, handletextpad=0.3)
style.save(fig, a.out)

"""Appendix Fig. A6: which feature class cross-validation selects in REG-A, by mechanism, degree and graph.

Share of the first 200 replications in which the cross-validated REG-A picks each feature class (sigma = 0, gamma = 1, p = 1/2, n = 2000).
One stacked bar per (mechanism, d); top row random regular, bottom row Erdos-Renyi. Linear classes in blue, quadratic classes in orange, the
neighbourhood range (1, 1+2, 1+2+3) as light to dark and as hatching, so the order reads in black and white.
Input: results/rev9/icv_classes.csv. Usage: python3 figA6_icv_classes.py
"""
import argparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import common, style

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="figA6_icv_classes.pdf")
ap.add_argument("--csv", default=common.RESULTS + "/rev9/icv_classes.csv")
a = ap.parse_args()
style.apply()
O = style.OKABE
d = pd.read_csv(a.csv)
CLS = ["1 linear", "1 quadratic", "1+2 linear", "1+2 quadratic", "1+2+3 linear", "1+2+3 quadratic"]
FC = ["#c6dbef", "#fdd0a2", "#6baed6", "#fd8d3c", "#08519c", "#a63603"]
HT = ["", "", "//", "//", "xx", "xx"]
MECH = ["linear", "interaction", "saturating", "sigmoid", "two_hop", "equilibrium"]
DS = [5, 10, 20, 40, 80]
d["fam"] = d.graph.str.split("_").str[0]
d["deg"] = d.graph.str.extract(r"_d(\d+)_")[0].astype(int)
assert set(d["class"]) == set(CLS) and (d.groupby(["graph", "mech"]).share.sum().sub(1).abs() < 1e-9).all()
fig, axes = plt.subplots(2, 1, figsize=(style.FULL, 3.7), sharex=True, gridspec_kw={"hspace": 0.28})
for ax, fam, title in zip(axes, ["rr", "er"], ["(a) random regular graphs", "(b) Erdős–Rényi graphs"]):
    for i, m in enumerate(MECH):
        for j, dg in enumerate(DS):
            x = i * (len(DS) + 1) + j
            t = d[(d.fam == fam) & (d.deg == dg) & (d.mech == m)].set_index("class").share
            bot = 0.0
            for c, fc, h in zip(CLS, FC, HT):
                v = t[c]
                if v > 0:
                    ax.bar(x, v, bottom=bot, width=0.9, color=fc, hatch=h, edgecolor="k", linewidth=0.3)
                bot += v
    ax.set_ylim(0, 1); ax.set_ylabel("share of replications")
    ax.set_title(title, loc="left", fontsize=8)
    ax.set_yticks([0, 0.5, 1]); ax.set_yticklabels(["0", "0.5", "1"])
    ax.set_xlim(-0.7, len(MECH) * (len(DS) + 1) - 1.3)
ticks = [i * (len(DS) + 1) + j for i in range(len(MECH)) for j in range(len(DS))]
axes[1].set_xticks(ticks); axes[1].set_xticklabels([str(dg) for _ in MECH for dg in DS], fontsize=7, rotation=90)
axes[1].tick_params(axis="x", length=2, pad=1.5)
for i, m in enumerate(MECH):
    axes[1].text(i * (len(DS) + 1) + (len(DS) - 1) / 2, -0.2, m.replace("_", " "), ha="center", va="top", fontsize=7.5,
                 transform=axes[1].get_xaxis_transform())
axes[1].set_xlabel("mechanism, and mean degree $d$ (vertical numbers) within it", labelpad=22)
h = [Patch(facecolor=fc, hatch=hh, edgecolor="k", linewidth=0.3, label=c) for c, fc, hh in zip(CLS, FC, HT)]
fig.legend(handles=h, loc="lower center", bbox_to_anchor=(0.5, 0.995), ncol=3, fontsize=7, handlelength=1.6, columnspacing=1.0,
           handletextpad=0.4)
style.save(fig, a.out)

"""F6: smallest k reaching 50% and 75% of the gap from the benchmark mean to the empirical floor, per selector, with 95%
bootstrap intervals; all-task targets (ridge, kNN, low-rank) and family targets (ridge). 90% is not drawn: the grid does not
reach it in most bootstrap draws for kNN and low-rank. Data: results/common_all_kfrac.csv, common_family_*_kfrac.csv."""
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from style import setup, FULL, SEL

RES, OUT = sys.argv[1], sys.argv[2]
SELS = ["random", "facility", "kmedoids", "pivqr", "aopt"]
fam = {n: pd.read_csv(f"{RES}/common_family_{n}_kfrac.csv") for n in ["Retrieval", "Classification", "ClusteringFast"]}
al = pd.read_csv(f"{RES}/common_all_kfrac.csv")
PANELS = [("all tasks, ridge", al, "ridge"), ("all tasks, kNN", al, "knn"), ("all tasks, low-rank", al, "lowrank"),
          ("Retrieval, ridge", fam["Retrieval"], "ridge"), ("Classification, ridge", fam["Classification"], "ridge"),
          ("ClusteringFast, ridge", fam["ClusteringFast"], "ridge")]
setup()
fig, axs = plt.subplots(2, 3, figsize=(FULL, 3.0), sharex=True, sharey=True, gridspec_kw=dict(wspace=0.06, hspace=0.5))
ys = {s: len(SELS) - 1 - i for i, s in enumerate(SELS)}
DY = {0.5: 0.17, 0.75: -0.17}
for ax, (title, d, pred), lab in zip(axs.flat, PANELS, "abcdef"):
    for sel in SELS:
        st = SEL[sel]
        for frac, dy in DY.items():
            r = d[(d.selector == sel) & (d.predictor == pred) & (d.fraction == frac)].iloc[0]
            y = ys[sel] + dy
            if np.isfinite(r.k_ci_lo):
                ax.plot([r.k_ci_lo, r.k_ci_hi], [y, y], color=st["color"], lw=1.1, solid_capstyle="butt", zorder=2)
            ax.plot([r.k_first], [y], marker="o" if frac == 0.5 else "s", ms=3.8, color=st["color"],
                    mfc=st["color"] if frac == 0.5 else "white", mew=1.0, zorder=3)
    ax.set_xscale("log"); ax.set_xticks([1, 2, 5, 10, 20, 50]); ax.set_xticklabels([1, 2, 5, 10, 20, 50])
    ax.set_xlim(0.8, 90); ax.set_ylim(-0.6, len(SELS) - 0.4)
    ax.set_yticks([ys[s] for s in SELS]); ax.set_yticklabels([SEL[s]["label"] for s in SELS])
    ax.grid(axis="y", lw=0)
    ax.set_title(f"({lab}) {title}", loc="left", fontsize=8, pad=2)
for ax in axs[1]:
    ax.set_xlabel("smallest revealed $k$")
h = [Line2D([], [], color="#444444", marker="o", ls="", ms=4, label="50% of gap"),
     Line2D([], [], color="#444444", marker="s", ls="", ms=4, mfc="white", mew=1.0, label="75% of gap")]
fig.legend(handles=h, loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.93), handletextpad=0.2, columnspacing=1.5)
fig.savefig(OUT, bbox_inches="tight", pad_inches=0.02)

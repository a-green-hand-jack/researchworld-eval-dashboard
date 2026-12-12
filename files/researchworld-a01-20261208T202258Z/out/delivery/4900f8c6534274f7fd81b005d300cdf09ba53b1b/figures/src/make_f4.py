"""F4 (claim C4, real data): cross-rule disagreement vs gap and density (target level, H4a) and vs
first-factor share (sub-board level, H4b).

Reads results/h4a_{helm,ollb}.csv.gz, results/h4b_{helm,ollb}.csv.gz (if present), results/h4_summary.json.
D = log((max_rule cost + 0.1) / (min_rule cost + 0.1)) over the eight rules, as in analysis's analyze_h4.py.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import common
import style

RULES = ["mean", "zmean", "median", "trimmed", "min", "borda", "plurality", "copeland"]
FLOOR = 0.1


def dscore(d):
    C = d[["cost_" + r for r in RULES]]
    d = d[C.notna().all(axis=1)].copy()
    C = C.loc[d.index]
    d["D"] = np.log((C.max(axis=1) + FLOOR) / (C.min(axis=1) + FLOOR))
    return d


def main():
    style.apply()
    S = json.load(open(common.RES / "h4_summary.json"))
    fig, axs = plt.subplots(1, 3, figsize=(5.5, 2.75))
    fig.subplots_adjust(left=0.085, right=0.985, top=0.84, bottom=0.36, wspace=0.42)
    cmap = plt.get_cmap("viridis")
    for ax, (b, name) in zip(axs[:2], [("helm", "HELM MMLU"), ("ollb", "Open LLM Leaderboard")]):
        d = dscore(pd.read_csv(common.RES / f"h4a_{b}.csv.gz"))
        sc = ax.scatter(d.gap, d.D, c=d.dens25, cmap=cmap, s=11, edgecolor="#333333", linewidth=0.3)
        ax.set_xscale("log")
        ax.set_xlabel("gap to leader (points)")
        ax.set_title(f"{name}\n$n$ = {len(d)} targets", fontsize=style.MIN_PT + 1)
        e = S[b]["H4a"]["D__dens25"]
        ax.text(0.97, 0.97, f"CV $R^2$: gap {e['r2_gap_only']:.2f}\nfull {e['r2_full']:.2f}", transform=ax.transAxes,
                ha="right", va="top", fontsize=style.MIN_PT, color=style.INK,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.85))
    axs[0].set_ylabel("rule disagreement $D$ (log ratio)")
    cax = fig.add_axes([0.085, 0.13, 0.45, 0.025])
    cb = fig.colorbar(sc, cax=cax, orientation="horizontal")
    cb.set_label("local density of rivals (dens25)", fontsize=style.MIN_PT)
    cb.ax.tick_params(labelsize=style.MIN_PT)
    ax = axs[2]
    p = common.RES / "h4b_ollb.csv.gz"
    if p.exists():
        d = pd.read_csv(p)
        d = d[np.isfinite(d.D)]
        for i, (n, g) in enumerate(d.groupby("n_sub")):
            ax.scatter(g.rho1, g.D, marker="osD^"[i % 4], s=12, c=[plt.get_cmap("Blues")(0.35 + 0.18 * i)],
                       edgecolor="#333333", linewidth=0.3, label=f"$n'$ = {n}")
    ax.set_xlabel("first-factor share $\\rho_1$")
    ax.set_title("OLLB sub-boards\n(model subsets, $m'$ = 6)", fontsize=style.MIN_PT + 1)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.42), ncol=2, frameon=False, handletextpad=0.2,
              columnspacing=0.8, borderpad=0.1)
    common.save(fig, "F4")
    plt.close(fig)


if __name__ == "__main__":
    main()

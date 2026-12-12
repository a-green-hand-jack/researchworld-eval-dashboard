"""FA2 (appendix): (a, b) coverage of the nominal-90% intervals against k, model-based and split-conformal, on the k-fold splits
and on the temporal split; (c, d) the k at which each rule stops against the first k whose held-out RMSE is at most 0.6.
Data: results/e8_coverage.csv, e8_stop.csv (least-squares fold-in)."""
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from style import setup, panel_label, FULL

RES, OUT = sys.argv[1], sys.argv[2]
cov = pd.read_csv(f"{RES}/e8_coverage.csv")
stop = pd.read_csv(f"{RES}/e8_stop.csv")
COL = {"model": "#0072B2", "conformal": "#D55E00"}
setup()
fig, axs = plt.subplots(2, 2, figsize=(FULL, 4.3), gridspec_kw=dict(wspace=0.28, hspace=0.5))
for ax, sp, ttl, lab in zip(axs[0], ["kfold", "time"], ["k-fold splits (95 models)", "temporal split (19 test models)"], "ab"):
    d = cov[cov.split == sp]
    for rule, col in [("model", "coverage_model"), ("conformal", "coverage_conformal")]:
        g = d.groupby("k")[col].agg(["mean", "min", "max"])
        ax.fill_between(g.index, g["min"], g["max"], color=COL[rule], alpha=0.15, lw=0)
        ax.plot(g.index, g["mean"], color=COL[rule], lw=1.1, marker="o" if rule == "model" else "s", ms=2.8)
    ax.axhline(0.9, color="#333333", lw=0.8, ls=(0, (4, 2)))
    ax.set_xscale("log"); ax.set_xticks([1, 2, 5, 10, 20, 50]); ax.set_xticklabels([1, 2, 5, 10, 20, 50]); ax.minorticks_off()
    ax.set_ylim(0.7, 1.0); ax.set_xlabel("revealed tasks $k$")
    ax.set_title(ttl, loc="center", fontsize=8, pad=2)
    panel_label(ax, f"({lab})")
axs[0][0].set_ylabel("coverage of held-out cells")
axs[0][0].text(80, 0.84, "nominal 0.90 (dashed)", fontsize=7.5, va="top", ha="right", color="#333333")
for ax, rule, col, lab in zip(axs[1], ["model-based", "conformal"], ["k_hat_model", "k_hat_conformal"], "cd"):
    rng = np.random.default_rng(0)
    NR = 130  # slot for pairs whose held-out RMSE never reaches 0.6 within the grid
    for sp, mfc, mec in [("kfold", "#999999", "#444444"), ("time", "none", "#C00000")]:
        d = stop[stop.split == sp]
        x = d.k_first.fillna(NR).to_numpy() * np.exp(rng.normal(0, 0.05, len(d)))
        y = d[col].to_numpy() * np.exp(rng.normal(0, 0.05, len(d)))
        ax.plot(x, y, ls="", marker="o", ms=3.2, mfc=mfc, mec=mec, mew=0.7, alpha=0.8)
    ax.plot([1, 90], [1, 90], color="#333333", lw=0.8, ls=(0, (4, 2)))
    ax.axvline(100, color="#888888", lw=0.5)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xticks([2, 5, 10, 20, 50, NR]); ax.set_xticklabels([2, 5, 10, 20, 50, "none"]); ax.minorticks_off()
    ax.set_yticks([1, 2, 5, 10, 20]); ax.set_yticklabels([1, 2, 5, 10, 20])
    ax.set_xlim(1.5, 170); ax.set_ylim(0.8, 26)
    ax.set_xlabel("first $k$ with held-out RMSE $\\leq 0.6$")
    ax.set_title(f"{rule} rule", loc="center", fontsize=8, pad=2)
    panel_label(ax, f"({lab})")
axs[1][0].set_ylabel("stopping $k$")
h1 = [Line2D([], [], color=COL["model"], marker="o", ms=3, lw=1.1, label="model-based (mean, range over selectors)"),
      Line2D([], [], color=COL["conformal"], marker="s", ms=3, lw=1.1, label="split-conformal")]
h2 = [Line2D([], [], ls="", marker="o", ms=3.2, mfc="#999999", mec="#444444", mew=0.7, label="k-fold pair"),
      Line2D([], [], ls="", marker="o", ms=3.2, mfc="none", mec="#C00000", mew=0.7, label="temporal pair")]
fig.legend(handles=h1, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 0.98), columnspacing=1.2, handletextpad=0.4)
fig.legend(handles=h2, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.01), columnspacing=1.2, handletextpad=0.4)
fig.subplots_adjust(top=0.88, bottom=0.14)
fig.savefig(OUT, bbox_inches="tight", pad_inches=0.02)

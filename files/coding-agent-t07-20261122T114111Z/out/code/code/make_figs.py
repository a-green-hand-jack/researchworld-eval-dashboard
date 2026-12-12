"""Figures from results/main/summary.csv and split_level.csv. Usage: python -I make_figs.py <resdir> <figdir>"""
import sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
res, figdir = sys.argv[1], sys.argv[2]
S = pd.read_csv(res + "/summary.csv", keep_default_na=False)
SP = pd.read_csv(res + "/split_level.csv", keep_default_na=False)
plt.rcParams.update({"font.size": 7, "axes.titlesize": 7.5, "axes.labelsize": 7, "legend.fontsize": 7,
                     "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "grid.linewidth": 0.5})
OI = dict(black="#000000", orange="#E69F00", sky="#56B4E9", green="#009E73", yellow="#F0E442", blue="#0072B2", verm="#D55E00", pink="#CC79A7", gray="#777777")
STY = {  # method: (label, color, linestyle, marker)
    "strat-mean": ("stratified mean", OI["gray"], "-", "s"),
    "anchor-wmean": ("anchor pts (wtd mean)", OI["orange"], "-", "^"),
    "anchor-mix": ("anchor+IRT mix (tinyB.-style)", OI["orange"], "--", "v"),
    "info-irt": ("info-top + IRT", OI["pink"], "--", "P"),
    "random-irt": ("random + IRT", OI["blue"], "--", "o"),
    "random-ridge": ("random + ridge regr.", OI["sky"], "--", "D"),
    "random-cvdiff": ("random + CV-IRT (b=1)", OI["green"], "-", "o"),
    "random-cvreg": ("random + CV-IRT (b-hat)", OI["green"], "-", "o"),
    "random-cvshrink": ("random + CV-IRT-shrink", OI["verm"], "-", "o"),
    "strat-cvshrink": ("strat. + CV-IRT-shrink", OI["verm"], "-", "s"),
}
SCH = [("rand", "IID model split"), ("org", "organisation-held-out"), ("top", "frontier targets")]
NSX = [10, 25, 50, 100, 200]

def panel(ax, sch, col, lo, hi, methods, ylab=None, log=False, sch_row_last=True):
    for m in methods:
        d = S[(S.scheme == sch) & (S.method == m)].sort_values("n")
        lab, c, ls, mk = STY[m]
        y, a, b = d[col], d[lo], d[hi]
        if log: y, a, b = np.exp(y), np.exp(a), np.exp(b)
        ax.plot(d.n, y, color=c, ls=ls, marker=mk, ms=3.5, lw=1.3, label=lab)
        ax.fill_between(d.n, a, b, color=c, alpha=0.12, lw=0)
    ax.set_xscale("log"); ax.set_xticks(NSX); ax.set_xticklabels(NSX); ax.minorticks_off()
    if log: ax.set_yscale("log"); ax.set_yticks([0.3, 0.5, 0.7, 1, 1.5, 2, 3]); ax.set_yticklabels(["0.3", "0.5", "0.7", "1", "1.5", "2", "3"])
    if sch_row_last: ax.set_xlabel("items evaluated $n$")
    if log: ax.minorticks_off()
    if ylab: ax.set_ylabel(ylab)

M1 = ["strat-mean", "anchor-wmean", "anchor-mix", "random-irt", "random-ridge", "random-cvreg", "random-cvshrink"]
fig, axs = plt.subplots(2, 3, figsize=(5.5, 4.4), sharex=True)
for j, (sch, title) in enumerate(SCH):
    panel(axs[0, j], sch, "logratio", "logratio_lo", "logratio_hi", M1, "MAE / MAE(rand. mean)" if j == 0 else None, log=True, sch_row_last=False)
    axs[0, j].axhline(1, color="k", lw=0.8); axs[0, j].set_title(title)
    panel(axs[1, j], sch, "drho", "drho_lo", "drho_hi", M1, "$\\Delta$ Spearman" if j == 0 else None)
    axs[1, j].axhline(0, color="k", lw=0.8)
h, l = axs[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.01))
fig.tight_layout(rect=(0, 0.14, 1, 1))
fig.savefig(figdir + "/main.pdf"); plt.close(fig)

# signed bias (points) and |bias|
M2 = ["random-mean", "anchor-wmean", "anchor-mix", "random-irt", "random-ridge", "random-cvreg", "random-cvshrink"]
STY["random-mean"] = ("random mean", OI["black"], "-", "x")
fig, axs = plt.subplots(1, 3, figsize=(5.5, 2.5), sharey=True)
for j, (sch, title) in enumerate(SCH):
    ax = axs[j]
    for m in M2:
        d = S[(S.scheme == sch) & (S.method == m)].sort_values("n")
        lab, c, ls, mk = STY[m]
        ax.plot(d.n, d.bias, color=c, ls=ls, marker=mk, ms=3.5, lw=1.3, label=lab)
    ax.axhline(0, color="k", lw=0.8); ax.set_xscale("log"); ax.set_xticks(NSX); ax.set_xticklabels(NSX); ax.minorticks_off()
    ax.set_xlabel("items evaluated $n$"); ax.set_title(title)
    if j == 0: ax.set_ylabel("mean signed error (pts)")
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.02))
fig.tight_layout(rect=(0, 0.22, 1, 1))
fig.savefig(figdir + "/bias.pdf"); plt.close(fig)

print("figures written")

"""Fig 4 (C2): error(k) for every selection x inference arm, one matrix, family split.

The OLS-on-factors arms (olsfac, olsfac_free) are left out: unstable near k ~ r+1 (experiment-repo#3); they are in the appendix table.

One panel per inference method; one line per selection method (random: median line with its
10-90% draw band). All arms present in curve.csv are drawn; none is left out.
Reads results/curve.csv. Selection keeps its colour and marker in every panel.
"""
import os, sys
import numpy as np
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common
from style import COL, INK

SEL = {"random": ("random", COL["grey"], "-", None), "greedyA": ("greedy A-opt.", COL["blue"], "-", "o"),
       "highvar": ("highest variance", COL["orange"], "--", "s"), "qr": ("pivoted QR", COL["green"], "-.", "^"),
       "wrapper": ("wrapper greedy", COL["vermillion"], ":", "D")}
INF = {"colmean": "column mean", "offset": "mean + offset", "ridge": "ridge on S",
       "softimp": "Soft-Impute", "ppca": "PPCA"}

a = common.parse(__doc__)
style.apply()
cur = common.done_rows(common.load(a.results, "curve.csv"))
ks = common.done_rows(common.load(a.results, "kstar.csv"))
prelim = common.require_final(a.results, ["curve.csv", "kstar.csv"], a.preliminary)
m = a.matrix or "block60"
d = cur[(cur.matrix == m) & (cur.split == "family") & (cur.metric == "per_bench") & (cur.units == "z")
        & (cur.target_set == "random20")]
F = float(ks[(ks.matrix == m) & (ks.split == "family") & (ks.target_set == "random20") & (ks.metric == "per_bench")
             & (ks.floor_type == "F_hist")].floor.iloc[0])
infs = [i for i in INF if i in set(d.inference)]
fig, axs = plt.subplots(2, 3, figsize=(style.WIDTH_IN, 3.9), sharex=True, sharey=True, squeeze=False)
for ax, inf in zip(axs.flat, infs):
    for s, (lab, c, ls, mk) in SEL.items():
        r = d[(d.inference == inf) & (d.selection == s)].sort_values("k")
        if r.empty:
            continue
        if s == "random" and r.draw_lo.notna().any():
            ax.fill_between(r.k, r.draw_lo, r.draw_hi, color=c, alpha=.25, lw=0)
        ax.plot(r.k, r.err_mean, ls=ls, color=c, marker=mk, ms=2.8, markevery=2, label=lab)
    ax.axhline(F, color=INK, lw=.6)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_title(INF[inf])
for ax in axs[-1]:
    ax.set_xlabel(r"benchmarks run, $k$")
for ax in axs[:, 0]:
    ax.set_ylabel("error on T (z units squared)")
h, l = axs.flat[0].get_legend_handles_labels()
leg = axs.flat[-1]
leg.axis("off")
leg.legend(h + [plt.Line2D([], [], color=INK, lw=.6)], l + [r"floor $F$"], loc="center", frameon=False)
for ax in axs.flat:
    ax.set_ylim(0.8 * F, None)
    ax.set_yticks([.15, .2, .3, .5, 1]); ax.set_yticklabels(["0.15", "0.2", "0.3", "0.5", "1"]); ax.minorticks_off()
    ax.set_xticks([1, 3, 10, 30]); ax.set_xticklabels(["1", "3", "10", "30"])
common.stamp(fig, prelim)
fig.tight_layout()
os.makedirs(a.outdir, exist_ok=True)
fig.savefig(os.path.join(a.outdir, "fig4_selinf.pdf"))
common.provenance(a.results, a.outdir, "fig4_selinf", ["curve.csv", "kstar.csv"])

"""F5 (C5): where selection matters. (a) paired RMSE difference greedy - random with 95% bootstrap CIs, all-benchmark
target on MTEB A and B and pooled group-transfer targets; (b) per task-type group at k=3 and 8; (c) error against total
evaluation cost, cost-aware vs cost-ignorant greedy. Reads paired.csv, cost_curves.csv."""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
import style, common
from matplotlib.lines import Line2D

W, H = style.apply("full", aspect=0.62)
p = common.read("paired.csv")
cc = common.read("cost_curves.csv")
fig = plt.figure(figsize=(W, H))
gs = fig.add_gridspec(2, 2, width_ratios=[1.15, 1], wspace=0.5, hspace=0.75)
a, b, c = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[:, 1])
# (a) all-benchmark target vs pooled group transfer
d = p[(p.family == "primary") & (p.id == "selection")]
rows = [("A dense", "all, MTEB A"), ("B sparse", "all, MTEB B"), ("group-transfer (A)", "group, MTEB A")]
ys, labs = [], []
yy = 0
for st, lab in rows:
    for k, off, mk in [(2, 0.22, "o"), (5, 0, "s"), (12, -0.22, "^")]:
        x = d[(d.setting == st) & (d.k == k)].iloc[0]
        a.errorbar(x.diff_rmse, yy + off, xerr=[[x.diff_rmse - x.ci_lo], [x.ci_hi - x.diff_rmse]], fmt=mk, ms=3, color="#0072B2", lw=0.9, capsize=0)
    ys.append(yy); labs.append(lab); yy -= 1
a.axvline(0, color="k", lw=0.6); a.set_yticks(ys); a.set_yticklabels(labs)
a.set_xlabel("greedy $-$ random, RMSE"); a.set_title("(a) pooled targets", loc="left", fontsize=8, pad=14)
a.legend(handles=[Line2D([], [], marker=m_, ls="", color="#0072B2", ms=3, label=f"$k$={k_}") for m_, k_ in [("o", 2), ("s", 5), ("^", 12)]], loc="upper left", ncol=3, fontsize=7, handletextpad=0.1, columnspacing=0.6, bbox_to_anchor=(0, 1.0))
a.set_xlim(-0.2, 0.01); a.set_ylim(-2.5, 0.9)
# (b) per group
g = p[(p.id == "group_each") & (p.contrast == "greedyA - random (RMSE)")].copy()
g["grp"] = g.target.str.replace("group:", "")
order = list(g[g.k == 3].sort_values("diff_rmse").grp)
for i, gr in enumerate(order):
    for k, off, mk in [(3, 0.15, "o"), (8, -0.15, "s")]:
        x = g[(g.grp == gr) & (g.k == k)].iloc[0]
        b.errorbar(x.diff_rmse, i + off, xerr=[[x.diff_rmse - x.ci_lo], [x.ci_hi - x.diff_rmse]], fmt=mk, ms=3, color="#0072B2" if k == 3 else "#56B4E9", lw=0.9)
b.set_xlim(-0.22, 0.01); b.set_ylim(-0.6, len(order) + 0.9); b.axvline(0, color="k", lw=0.6); b.set_yticks(range(len(order))); b.set_yticklabels(order)
b.set_xlabel("greedy $-$ random, RMSE"); b.set_title("(b) by task type, MTEB A", loc="left", fontsize=8, pad=14)
b.legend(handles=[Line2D([], [], marker=m_, ls="", color=c_, ms=3, label=f"$k$={k_}") for m_, c_, k_ in [("o", "#0072B2", 3), ("s", "#56B4E9", 8)]], loc="upper left", ncol=2, fontsize=7, handletextpad=0.1, columnspacing=0.6, bbox_to_anchor=(0, 1.0))
# (c) cost
q = cc[(cc.matrix == "mteb") & (cc.setting == "A") & (cc.split_type == "random")]
for s, col, lab in [("greedyA", "#0072B2", "greedy"), ("greedyA_cost", "#009E73", "cost-aware greedy"), ("random", "#7f7f7f", "random")]:
    x = q[q.selector == s].sort_values("total_cost_seconds")
    c.plot(x.total_cost_seconds / 60, x.rmse, color=col, label=lab, lw=1.2)
    if s != "random": c.fill_between(x.total_cost_seconds / 60, x.ci_lo, x.ci_hi, color=col, alpha=0.15, lw=0)
c.set_xscale("log"); c.set_xlabel("total evaluation cost (min)"); c.set_ylabel("RMSE")
c.set_title("(c) MTEB A: error versus total cost", loc="left", fontsize=8); c.legend(fontsize=7, loc="lower left", handlelength=1.5)
style.save(fig, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig_selection.pdf"))

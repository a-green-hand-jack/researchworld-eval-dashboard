"""app_cost (appendix): error against the total evaluation cost of the observed benchmarks, cost-aware against cost-ignorant
greedy selection and random selection (random split, factor posterior). Reads cost_curves.csv."""
import os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common

W, H = style.apply("full", aspect=0.40)
c = common.read("cost_curves.csv")
PAN = [("mteb", "A", "(a) MTEB A"), ("mteb", "B", "(b) MTEB B"), ("oll_v1", "dense", "(c) Open LLM Lb. v1")]
SEL = [("random", "random", "random"), ("greedyA", "greedy", "greedy, cost-ignorant"), ("greedyA_cost", "greedy_cost", "greedy, cost-aware")]
fig, axs = plt.subplots(1, 3, figsize=(W, H), gridspec_kw=dict(wspace=0.38))
for ax, (m, st, title) in zip(axs, PAN):
    d0 = c[(c.matrix == m) & (c.setting == st) & (c.split_type == "random")]
    for s, sty, lab in SEL:
        d = d0[d0.selector == s].sort_values("total_cost_seconds")
        if not len(d): continue
        kf = common.last_full_k(m, st)
        full = d if kf is None else d[d.k <= kf]
        ax.plot(full.total_cost_seconds, full.rmse, label=lab, markevery=max(1, len(full) // 6), **style.style(sty))
        ax.fill_between(full.total_cost_seconds, full.ci_lo, full.ci_hi, color=style.METHODS[sty][0], alpha=0.15, lw=0)
        if kf is not None:
            t = d[d.k >= kf].sort_values("k"); ax.plot(t.total_cost_seconds, t.rmse, color=style.METHODS[sty][0], ls=":", lw=0.8)
    ax.set_xscale("log"); ax.set_title(title, loc="left", fontsize=8); ax.set_xlabel("cost of the $k$ observed (s)")
axs[0].set_ylabel("RMSE (std. units)")
hd = [Line2D([], [], label=lab, **style.style(sty)) for _, sty, lab in SEL]
fig.legend(handles=hd, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=4, fontsize=8, handlelength=1.6, columnspacing=1.0)
style.save(fig, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_cost.pdf"))

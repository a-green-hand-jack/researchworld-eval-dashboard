"""app_gap (appendix): the gap-closed curve G(k) (fixed random-25% target) with 95% bootstrap bands: greedy + FA under the
three split types and random + FA (random split), with the 0.8 / 0.9 / 0.95 levels read off in tab_kstar. Reads gap_closed.csv."""
import os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common

W, H = style.apply("full", aspect=0.42)
g = common.read("gap_closed.csv")
PAN = [("mteb", "A", "(a) MTEB A"), ("mteb", "B", "(b) MTEB B"), ("oll_v1", "dense", "(c) Open LLM Lb. v1")]
SPL = [("random", "#0072B2", "-", "s"), ("family", "#E69F00", "-", "o"), ("temporal", "#D55E00", "-", "^")]
fig, axs = plt.subplots(1, 3, figsize=(W, H), gridspec_kw=dict(wspace=0.38))
for ax, (m, st, title) in zip(axs, PAN):
    d0 = g[(g.matrix == m) & (g.setting == st) & (g.target == "random25") & (g.inference == "fa") & (g.k <= 40)]
    for sp, col, ls, mk in SPL:
        d = d0[(d0.split_type == sp) & (d0.selector == "greedyA")].sort_values("k")
        if not len(d): continue
        kf = common.last_full_k(m, st, sp)
        full = d if kf is None else d[d.k <= kf]
        ax.plot(full.k, full.G, color=col, ls=ls, marker=mk, markevery=4)
        if kf is not None: ax.plot(d[d.k >= kf].k, d[d.k >= kf].G, color=col, ls=":", lw=0.8)
        ax.fill_between(full.k, full.G_lo, full.G_hi, color=col, alpha=0.12, lw=0)
    d = d0[(d0.split_type == "random") & (d0.selector == "random")].sort_values("k")
    kf = common.last_full_k(m, st)
    full = d if kf is None else d[d.k <= kf]
    ax.plot(full.k, full.G, color="#7f7f7f", ls="--", marker="o", markevery=4)
    if kf is not None: ax.plot(d[d.k >= kf].k, d[d.k >= kf].G, color="#7f7f7f", ls=":", lw=0.8)
    for a in (0.8, 0.9, 0.95): ax.axhline(a, color="0.6", lw=0.5, ls=":")
    ax.set_xlim(0, 40); ax.set_ylim(0, 1.0); ax.set_title(title, loc="left", fontsize=8); ax.set_xlabel("benchmarks run, $k$")
axs[0].set_ylabel("gap closed $G(k)$")
hd = [Line2D([], [], color=col, ls=ls, marker=mk, label=f"greedy, {sp}") for sp, col, ls, mk in SPL]
hd += [Line2D([], [], color="#7f7f7f", ls="--", marker="o", label="random, random split")]
fig.legend(handles=hd, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=3, fontsize=8, handlelength=1.6, columnspacing=0.8)
style.save(fig, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_gap.pdf"))

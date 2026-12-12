"""Fig. 2: paired MSE difference to random S against k (FA predictor), blocks A, E, setting B.

A, E: e1_{A,E}_sel_vs_random.csv (all k, bootstrap CI over held-out models, uncorrected p) and
e1_{A,E}_primary_selectors.csv (k = 3, 10, 20: the pre-declared family with Holm p).
B: e2_B_selector_vs_random.csv (Holm over 35 tests, column p_holm).
Filled marker = Holm-significant at 0.05; open marker = tested in the Holm family, not significant;
no marker = not in a Holm family (A, E at k outside 3/10/20).
"""
from common import *

SEL_AE = ["aopt_comp", "aopt", "greedy_ridge", "kmedoids", "pivqr"]
SEL_B = ["aopt_avail", "aopt_comp", "greedy_ridge", "kmedoids", "covered"]
YB = (-0.7, 0.62)

fig, axes = plt.subplots(1, 3, figsize=(FULL_W, 2.4), layout="constrained",
                         gridspec_kw=dict(width_ratios=[1.15, 1, 0.85]))
for ax, blk in zip(axes[:2], "AE"):
    d = read(f"e1_{blk}_sel_vs_random.csv")
    d = d[d.method == "fa"]
    prim = read(f"e1_{blk}_primary_selectors.csv")
    prim = prim[prim.method == "fa"].set_index(["selector", "k"])
    ks = sorted(d.k.unique())
    ax.axhline(0, color="black", lw=0.8, zorder=1)
    for s in SEL_AE:
        x = d[d.selector == s].sort_values("k")
        st = STYLE[s]
        ax.fill_between(x.k, x.lo, x.hi, color=st["color"], alpha=0.10, lw=0)
        ax.plot(x.k, x.diff_mse, color=st["color"], ls=st["ls"], lw=1.0, zorder=3)
        for _, r in x.iterrows():
            if (s, r.k) in prim.index:
                sig = bool(prim.loc[(s, r.k), "holm_reject"])
                ax.plot(r.k, r.diff_mse, marker=st["marker"], ms=4.5, color=st["color"], ls="none",
                        mfc=st["color"] if sig else "white", mew=0.9, zorder=4)
    logk_axis(ax, ks)
    ax.set_xlabel("benchmarks run, $k$")
    ax.set_title(f"block {blk}", fontsize=8.5)
axes[0].set_ylim(-0.3, 0.23)
axes[1].set_ylim(-0.3, 0.23)
axes[0].set_ylabel("MSE(selector) $-$ MSE(random)")

ax = axes[2]
b = read("e2_B_selector_vs_random.csv")
b = b[b.method == "fa"]
ax.axhline(0, color="black", lw=0.8, zorder=1)
for s in SEL_B:
    x = b[b.selector == s].sort_values("k")
    st = STYLE[s]
    lo, hi = x.lo.clip(*YB), x.hi.clip(*YB)
    ax.fill_between(x.k, lo, hi, color=st["color"], alpha=0.10, lw=0)
    y = x["mean"].clip(*YB)
    ax.plot(x.k, y, color=st["color"], ls=st["ls"], lw=1.0, zorder=3)
    for _, r in x.iterrows():
        sig = r.p_holm < 0.05
        ax.plot(r.k, min(r["mean"], YB[1]), marker=st["marker"], ms=4.5, color=st["color"], ls="none",
                mfc=st["color"] if sig else "white", mew=0.9, zorder=4)
logk_axis(ax, b.k)
ax.set_ylim(*YB)
ax.set_xlabel("benchmarks run, $k$")
ax.set_title("setting B (sparse)", fontsize=8.5)
ax.annotate("k-medoids, $k{=}1$: $+0.87$\n(CI to $+2.6$), off scale", xy=(1, YB[1]), xytext=(1.5, 0.5),
            fontsize=8, color=STYLE["kmedoids"]["color"], ha="left", va="center",
            arrowprops=dict(arrowstyle="->", color=STYLE["kmedoids"]["color"], lw=0.8))

# one key for the selectors of A/E and the two B-only names
h = []
from matplotlib.lines import Line2D
for s in ["aopt_comp", "aopt", "greedy_ridge", "kmedoids", "pivqr", "covered"]:
    st = STYLE[s]
    h.append(Line2D([], [], color=st["color"], marker=st["marker"], ms=4.5, lw=1.0,
                    label="A-opt (B: availability-constrained)" if s == "aopt" else st["label"]))
h.append(Line2D([], [], color="k", marker="o", mfc="k", ls="none", ms=4.5, label="Holm-significant"))
h.append(Line2D([], [], color="k", marker="o", mfc="white", ls="none", ms=4.5, label="tested, n.s."))
fig.legend(handles=h, loc="outside lower center", ncol=4, handlelength=2.0, columnspacing=1.0)
save(fig, "fig_selector_effect")

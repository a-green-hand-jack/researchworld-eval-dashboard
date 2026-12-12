"""fig_curves (claim C4, with C2/C5 at a glance): error(k) on the three matrices (random split, fixed random-25% target):
greedy and random selection with the factor posterior, greedy with ridge, benchmark mean E0, empirical floor E_F,
finite-history forecast and fitted lower bound. Reads curves.csv, reference.csv."""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common

W, H = style.apply("full", aspect=0.42)
c = common.read("curves.csv"); r = common.read("reference.csv")
PAN = [("mteb", "A", "(a) MTEB A, dense"), ("mteb", "B", "(b) MTEB B, sparse"), ("oll_v1", "dense", "(c) Open LLM Lb. v1")]
fig, axs = plt.subplots(1, 3, figsize=(W, H), gridspec_kw=dict(wspace=0.38))
LINES = [("random", "fa", "random + FA", style.style("random")), ("greedyA", "fa", "greedy + FA", style.style("greedy")),
         ("greedyA", "ridge", "greedy + ridge", dict(color="#56B4E9", marker="v", linestyle="-"))]
for ax, (m, st, title) in zip(axs, PAN):
    sel = dict(matrix=m, setting=st, split_type="random", target="random25")
    cc = c[c.metric == "rmse"]; rr = r
    for k_, v in sel.items(): cc = cc[cc[k_] == v]; rr = rr[rr[k_] == v]
    for s, i, lab, sty in LINES:
        d = cc[(cc.selector == s) & (cc.inference == i) & (cc.k <= 40)].sort_values("k")
        # k beyond which fewer than 95% of the test models still have k usable benchmarks (matrix B): drawn dashed, not like for like
        ok = (d.n_test_models >= 0.95 * d.n_test_models.max()).to_numpy()
        n_ok = int(ok.sum())
        ax.plot(d.k[:n_ok], d.value[:n_ok], markevery=4, label=lab, **sty)
        if n_ok < len(d):
            ax.plot(d.k[n_ok - 1:], d.value[n_ok - 1:], color=sty["color"], ls=":", lw=0.8)
            if (s, i) == ("greedyA", "fa"): ax.axvline(d.k.iloc[n_ok - 1], color="0.7", lw=0.6)
        if i == "fa": ax.fill_between(d.k[:n_ok], d.ci_lo[:n_ok], d.ci_hi[:n_ok], color=sty["color"], alpha=0.15, lw=0)
    e0 = rr[rr.kind == "E0_mean_predictor"].rmse.iloc[0]
    fl = rr[rr.kind.str.startswith("floor_best_of")].rmse.iloc[0]
    ax.axhline(e0, color="0.4", lw=0.8, ls=(0, (1, 2)))
    ax.axhline(fl, color=style.METHODS["floor"][0], lw=1.0, ls="--")
    for kind, col, ls in [("predicted_finiteM", "#CC79A7", "-."), ("lower_bound_fitted", "k", ":")]:
        x = rr[(rr.kind == kind) & (rr.k <= 40)].sort_values("k")
        ax.plot(x.k, x.rmse, color=col, ls=ls, lw=1.0)
    ax.set_xlim(0, 40); ax.set_title(title, loc="left", fontsize=8); ax.set_xlabel("benchmarks run, $k$")
axs[0].set_ylabel("RMSE (std. units)")
hd = [Line2D([], [], label=lab, **sty) for _, _, lab, sty in LINES]
hd += [Line2D([], [], color="0.4", ls=(0, (1, 2)), label="mean $E_0$"), Line2D([], [], color=style.METHODS["floor"][0], ls="--", label="floor $E_F$"),
       Line2D([], [], color="#CC79A7", ls="-.", label="forecast"), Line2D([], [], color="k", ls=":", label="lower bound")]
fig.legend(handles=hd, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=4, fontsize=8, handlelength=1.6, columnspacing=0.8)
style.save(fig, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig_curves.pdf"))

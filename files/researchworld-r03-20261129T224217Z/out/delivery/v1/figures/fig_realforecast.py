"""F4 (C2/C3, H1): fitted-model prediction against measured greedy error on the real matrices (random split),
and the likelihood-chosen rank against the effective rank as a function of history size M.
Reads reference.csv, rank.csv."""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
import style, common

W, H = style.apply("full", aspect=0.78)
r = common.read("reference.csv")
rk = common.read("rank.csv")
fig, axs = plt.subplots(2, 2, figsize=(W, H), gridspec_kw=dict(wspace=0.32, hspace=0.5))
PAN = [("mteb", "A", "(a) MTEB A, $M$=86 in history"), ("mteb", "B", "(b) MTEB B"), ("oll_v1", "dense", "(c) Open LLM Lb. v1")]
KINDS = [("lower_bound_fitted", "lower bound", dict(color="k", ls=":", lw=1.0)),
         ("predicted_plugin", "plug-in prediction", dict(color="#D55E00", ls="--", lw=1.0)),
         ("predicted_finiteM", "finite-$M$ prediction", dict(color="#CC79A7", ls="-.", lw=1.0))]
for ax, (m, st, t) in zip(axs.flat, PAN):
    d = r[(r.matrix == m) & (r.setting == st) & (r.split_type == "random") & (r.target == "random25")]
    d1 = d[(d.kind == "measured_greedyA_fa") & (d.k <= 40)].sort_values("k")
    ax.fill_between(d1.k, d1.lo, d1.hi, color="#0072B2", alpha=0.2, lw=0)
    ax.plot(d1.k, d1.rmse, color="#0072B2", lw=1.3, label="measured (greedy)")
    for kind, lab, kw in KINDS:
        x = d[(d.kind == kind) & (d.k <= 40)].sort_values("k")
        if len(x): ax.plot(x.k, x.rmse, label=lab, **kw)
    ax.set_xlim(0, 40); ax.set_title(t, loc="left", fontsize=8); ax.set_xlabel("benchmarks run, $k$")
axs[0, 0].set_ylabel("RMSE (std. units)")
axs[0, 1].legend(loc="upper right", fontsize=7, handlelength=2.0, labelspacing=0.25)
ax = axs[1, 1]
for m, c, lab in [("mteb_A", "#0072B2", "MTEB A"), ("oll_v1", "#009E73", "Open LLM v1")]:
    d = rk[rk.matrix == m].sort_values("M")
    ax.plot(d.M, d.r_hat_median, "o-", ms=3, color=c, label=f"{lab}: CV rank")
    ax.plot(d.M, d.rank_eff_white_median, "s--", ms=3, color=c, mfc="none", label=f"{lab}: effective rank")
ax.set_xscale("log"); ax.set_xlabel("history models $M$"); ax.set_ylabel("rank (median of 20)")
ax.set_title("(d) rank versus $M$", loc="left", fontsize=8)
ax.legend(loc="lower right", fontsize=7, handlelength=2.0, labelspacing=0.25, bbox_to_anchor=(1.05, -0.02))
style.save(fig, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig_realforecast.pdf"))

"""Fig. holdout (claim C4): random held-out models vs held-out model families (leave-family-out), per data set.

usage: python fig_holdout.py EXPERIMENT_REPO OUT_PDF [--selectors random,greedyA_fa]
Reads results/curves_<dataset>.csv experiments 'random+tgt0.3' (solid), 'group+tgt0.3' (dashed, open markers) and, where it
exists (Open LLM Leaderboard only), 'time+tgt0.3' (dash-dot, square markers), FA predictor, metric rmse_std; same fixed target
benchmarks in all. Only data sets that have both random and leave-family-out are drawn.
Bands: 95% bootstrap over held-out models, computed in experiment-repo.
"""
import argparse, os, sys
import pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

ap = argparse.ArgumentParser()
ap.add_argument("repo"); ap.add_argument("out")
ap.add_argument("--selectors", default="random,greedyA_fa"); ap.add_argument("--metric", default="rmse_std")
a = ap.parse_args()
style.apply()
res = os.path.join(a.repo, "results")
sels = a.selectors.split(",")
rnd, f1, n1 = style.load_curves(res, "random+tgt0.3", a.metric)
grp, f2, n2 = style.load_curves(res, "group+tgt0.3", a.metric)
tim, f3, n3 = style.load_curves(res, "time+tgt0.3", a.metric)
gd, td = dict(grp), dict(tim)
parts = [(d, t, gd[d], td.get(d)) for d, t in rnd if d in gd]
n = len(parts); ncol = 3; nrow = (n + ncol) // ncol
fig, axes = plt.subplots(nrow, ncol, figsize=(5.5, 1.95 * nrow), squeeze=False)
axes = list(axes.flat)
handles, notes, files = {}, [], []
for ax, (d, tr, tg, tt) in zip(axes, parts):
    for s in sels:
        for t, scheme, ls, filled in ((tr, "random-model", "-", True), (tg, "leave-family-out", "--", False), (tt, "temporal", "-.", False)):
            if t is None:
                continue
            u = t[(t.selector == s) & (t.predictor == "fa") & (t.k > 0)].sort_values("k")
            col = style.SEL_COLOR[s]
            handles[(s, scheme)], = ax.plot(u.k, u.value, ls, color=col, marker=style.SEL_MARK[s], ms=2.8, lw=1.1, mfc=col if filled else "white")
            if scheme == "temporal":
                handles[(s, scheme)].set_marker("s")
            ax.fill_between(u.k, u.ci_lo, u.ci_hi, color=col, alpha=0.10, lw=0)
    for t, ls in ((tr, ":"), (tg, ":")):
        m = t[(t.selector == "none") & (t.k == 0)]
        if len(m):
            ax.axhline(m.value.iloc[0], color="0.2", ls=ls, lw=0.8, alpha=0.7)
    style.logk_axis(ax, max(tr.k.max(), tg.k.max())); ax.set_ylim(0, None); ax.set_title(style.DATA_NAME[d])
    ax.set_xlabel("benchmarks run, $k$")
    notes.append(f"{d}: random n_seeds={int(tr.n_seeds.min())}, leave-family-out n_seeds={int(tg.n_seeds.min())}, n_heldout_models={int(tr.n_heldout_models.max())}/{int(tg.n_heldout_models.max())}")
    files.append(f"curves_{d}.csv")
    if tt is not None:
        notes[-1] += f", temporal n_seeds={int(tt.n_seeds.min())}"
for ax in axes[::ncol]:
    ax.set_ylabel("held-out RMSE (std. units)")
for ax in axes[ncol * (nrow - 1):]:
    ax.set_xlabel("benchmarks run, $k$")
for ax in axes[n:]:
    ax.axis("off")
la = axes[n]
hs = [handles[(s, sc)] for s in sels for sc in ("random-model", "leave-family-out")]
labels = [f"{style.SEL_NAME[s]}, {sc}" for s in sels for sc in ("random models", "held-out families")]
if tim:
    hs.append(plt.Line2D([], [], color="0.2", ls="-.", marker="s", mfc="white", ms=2.8, lw=1.1)); labels.append("later models (OLB only)")
hs.append(plt.Line2D([], [], color="0.2", ls=":", lw=0.9)); labels.append("none run (column mean)")
la.legend(hs, labels, frameon=False, loc="center left", handlelength=2.2, title="FA predictor", title_fontsize=8, fontsize=8)
fig.tight_layout(pad=0.3, w_pad=0.6, h_pad=0.6)
fig.savefig(a.out)
style.provenance(a.repo, a.out, files, f"experiments random+tgt0.3 / group+tgt0.3, predictor=fa, metric={a.metric}; " + "; ".join(notes))

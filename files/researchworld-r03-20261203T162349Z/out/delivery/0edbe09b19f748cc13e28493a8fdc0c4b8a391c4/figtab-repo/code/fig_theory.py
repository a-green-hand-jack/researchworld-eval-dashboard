"""Fig. theory (claim C3, real matrices): observed held-out error vs k next to the theory curve, per data set.

usage: python fig_theory.py EXPERIMENT_REPO OUT_PDF [--r 3] [--selectors random,greedyA_fa]
Reads results/theory_real.csv. Markers: observed held-out MSE (std. units) of the FA predictor with its 95% bootstrap
band over held-out models; lines: theory MSE of the rank-R factor-analysis model fitted in-sample on all models of the
data set (so it is a fit-quality check of the theory, not a held-out prediction); R = --r.
"""
import argparse, os, sys
import pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

ap = argparse.ArgumentParser()
ap.add_argument("repo"); ap.add_argument("out")
ap.add_argument("--r", type=int, default=3); ap.add_argument("--selectors", default="random,greedyA_fa")
a = ap.parse_args()
style.apply()
res = os.path.join(a.repo, "results")
t = pd.read_csv(os.path.join(res, "theory_real.csv"))
sels = a.selectors.split(",")
parts = [(d, t[t.dataset == d]) for d in style.DATA_ORDER if (t.dataset == d).any()]
n = len(parts); ncol = 3; nrow = (n + ncol) // ncol
fig, axes = plt.subplots(nrow, ncol, figsize=(5.5, 1.95 * nrow), squeeze=False)
handles, notes = {}, []
for ax, (d, u) in zip(axes.flat, parts):
    rr = a.r if (u.fa_rank_theory == a.r).any() else int(u.fa_rank_theory.max())
    for s in sels:
        v = u[(u.selector == s) & (u.fa_rank_theory == rr)].sort_values("k")
        if v.empty:
            continue
        col = style.SEL_COLOR[s]
        handles[(s, "obs")] = ax.errorbar(v.k, v.observed_mse_std, [v.observed_mse_std - v.observed_ci_lo, v.observed_ci_hi - v.observed_mse_std],
                                          fmt=style.SEL_MARK[s], color=col, ms=3, lw=0.8, capsize=0)
        handles[(s, "th")], = ax.plot(v.k, v.theory_mse_std, "-", color=col, lw=1.2)
    notes.append(f"{d}: theory rank R={rr}, n_seeds={int(u.n_seeds.min())}-{int(u.n_seeds.max())}, n_heldout_models={int(u.n_heldout_models.max())}")
    style.logk_axis(ax, u.k.max()); ax.set_ylim(0, None); ax.set_title(style.DATA_NAME[d])
for ax in axes[:, 0]:
    ax.set_ylabel("held-out MSE (std. units)")
for ax in axes[-1]:
    ax.set_xlabel("benchmarks run, $k$")
for ax in axes.flat[n:]:
    ax.axis("off")
hs = [handles[(s, "obs")] for s in sels] + [handles[(sels[0], "th")]]
labels = [f"{style.SEL_NAME[s]}, observed" for s in sels] + ["theory (FA fit)"]
hs[-1] = plt.Line2D([], [], color="0.3", lw=1.2)
axes.flat[n].legend(hs, labels, frameon=False, loc="center left", handlelength=1.8)
fig.tight_layout(pad=0.3, w_pad=0.6, h_pad=0.6)
fig.savefig(a.out)
style.provenance(a.repo, a.out, ["theory_real.csv"], f"theory rank requested R={a.r}; metric=mse_std; " + "; ".join(notes))

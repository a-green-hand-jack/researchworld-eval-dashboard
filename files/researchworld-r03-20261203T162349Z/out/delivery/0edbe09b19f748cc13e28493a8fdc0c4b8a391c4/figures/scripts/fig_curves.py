"""Fig. curves (claim C1): held-out error vs k, one panel per data set.

usage: python fig_curves.py EXPERIMENT_REPO OUT_PDF [--experiment random+tgt0.3] [--metric rmse_std]
Reads EXPERIMENT_REPO/results/curves_<dataset>.csv. Curves: selection policies with the FA predictor, plus random
selection with kNN; anchors: k=0 column mean (dotted) and the leave-one-benchmark-out reference of FA ("all others run") (dashed).
Bands: 95% bootstrap over held-out models (computed in experiment-repo).
"""
import argparse, os, sys
import pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

ap = argparse.ArgumentParser()
ap.add_argument("repo"); ap.add_argument("out")
ap.add_argument("--experiment", default="random+tgt0.3"); ap.add_argument("--metric", default="rmse_std")
ap.add_argument("--selectors", default="random,maxvar,medoids,greedyA_fa")
a = ap.parse_args()
style.apply()
res = os.path.join(a.repo, "results")
info = pd.read_csv(os.path.join(res, "datasets.csv")).set_index("dataset")
files, parts, notes = [], [], []
for d in style.DATA_ORDER:
    f = os.path.join(res, f"curves_{d}.csv")
    if not os.path.exists(f):
        continue
    t = pd.read_csv(f)
    t = t[(t.experiment == a.experiment) & (t.metric == a.metric)]
    if len(t):
        parts.append((d, t)); files.append(os.path.basename(f))
        notes.append(f"{d}: n_seeds={int(t.n_seeds.min())}-{int(t.n_seeds.max())}, n_heldout_models={int(t.n_heldout_models.max())}")
n = len(parts); ncol = 3; nrow = (n + ncol) // ncol  # one extra cell for the legend
fig, axes = plt.subplots(nrow, ncol, figsize=(5.5, 1.78 * nrow), squeeze=False, sharey=False)
sels = a.selectors.split(",")
handles = {}
for ax, (d, t) in zip(axes.flat, parts):
    for s in sels:
        for pred, ls in (("fa", "-"), ("knn", "--")):
            if pred == "knn" and s != "random":
                continue
            u = t[(t.selector == s) & (t.predictor == pred) & (t.k > 0)].sort_values("k")
            if not len(u):
                continue
            col = style.SEL_COLOR[s]
            h, = ax.plot(u.k, u.value, ls, color=col, marker=style.SEL_MARK[s], lw=1.2 if pred == "fa" else 0.9, ms=2.8,
                         mfc="white" if pred == "knn" else col)
            ax.fill_between(u.k, u.ci_lo, u.ci_hi, color=col, alpha=0.12, lw=0)
            handles[(s, pred)] = h
    m = t[(t.selector == "none") & (t.k == 0)]
    if len(m):
        handles["mean"] = ax.axhline(m.value.iloc[0], color="0.2", ls=":", lw=1)
    fl = t[(t.selector == "LOBO") & (t.predictor == "fa")]
    if len(fl):
        handles["floor"] = ax.axhline(fl.value.iloc[0], color="0.2", ls="--", lw=0.9)
    style.logk_axis(ax, t.k.max()); ax.set_ylim(0, None)
    ax.set_title(style.DATA_NAME[d])
for ax in axes[:, 0]:
    ax.set_ylabel("held-out RMSE (std. units)")
for ax in axes[-1]:
    ax.set_xlabel("benchmarks run, $k$")
for ax in axes.flat[n:]:
    ax.axis("off")
labels, hs = [], []
for s in sels:
    labels.append(style.SEL_NAME[s]); hs.append(handles[(s, "fa")])
if ("random", "knn") in handles:
    labels.append("random, kNN predictor"); hs.append(handles[("random", "knn")])
labels += ["none run (column mean)", "all others run (ref.)"]; hs += [handles["mean"], handles["floor"]]
axes.flat[n].legend(hs, labels, title="selection (FA predictor)", title_fontsize=8, frameon=False, loc="center left", fontsize=8, handlelength=2.2)
fig.tight_layout(pad=0.3, w_pad=0.6, h_pad=0.6)
fig.savefig(a.out)
style.provenance(a.repo, a.out, files, f"experiment={a.experiment}, metric={a.metric}; " + "; ".join(notes))

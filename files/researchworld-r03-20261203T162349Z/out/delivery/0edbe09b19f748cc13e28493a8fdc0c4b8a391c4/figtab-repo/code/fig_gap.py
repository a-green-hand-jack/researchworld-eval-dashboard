"""Fig. gap (claim C2): paired MSE ratio of a selection policy vs random selection (same predictor, same held-out models
and targets), vs k, one panel per data set. Ratio < 1: the policy has lower held-out MSE than random selection.

usage: python fig_gap.py EXPERIMENT_REPO OUT_PDF [--experiment random+tgt0.3] [--predictor fa]
Reads EXPERIMENT_REPO/results/paired_gap_<dataset>.csv (comparison == 'selector', metric == 'mse_std_ratio');
bands are the 95% bootstrap-over-held-out-models CIs computed in experiment-repo.
"""
import argparse, os, sys
import pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

ap = argparse.ArgumentParser()
ap.add_argument("repo"); ap.add_argument("out")
ap.add_argument("--experiment", default="random+tgt0.3"); ap.add_argument("--predictor", default="fa")
ap.add_argument("--selectors", default="maxvar,hub,stratified,medoids,greedyA_fa")
a = ap.parse_args()
style.apply()
res = os.path.join(a.repo, "results")
sels = a.selectors.split(",")
files, parts, notes = [], [], []
for d in style.DATA_ORDER:
    f = os.path.join(res, f"paired_gap_{d}.csv")
    if not os.path.exists(f):
        continue
    t = pd.read_csv(f)
    t = t[(t.experiment == a.experiment) & (t.comparison == "selector") & (t.metric == "mse_std_ratio")]
    if len(t):
        parts.append((d, t)); files.append(os.path.basename(f))
        notes.append(f"{d}: n_heldout_models={int(t.n_heldout_models.max())}")
n = len(parts); ncol = 3; nrow = (n + ncol - 1) // ncol
fig, axes = plt.subplots(nrow, ncol, figsize=(5.5, 1.85 * nrow), squeeze=False)
handles = {}
for ax, (d, t) in zip(axes.flat, parts):
    for s in sels:
        u = t[(t.method_a == f"{s}|{a.predictor}") & (t.method_b == f"random|{a.predictor}")].sort_values("k")
        if not len(u):
            continue
        col = style.SEL_COLOR[s]
        handles[s], = ax.plot(u.k, u.gap, "-", color=col, marker=style.SEL_MARK[s], ms=2.8, lw=1.2)
        ax.fill_between(u.k, u.ci_lo, u.ci_hi, color=col, alpha=0.13, lw=0)
    ax.axhline(1, color="0.2", lw=0.9)
    style.logk_axis(ax, t.k.max())
    ax.set_xlim(0.85, t.k.max() * 1.15)
    ax.set_title(style.DATA_NAME[d])
for ax in axes[:, 0]:
    ax.set_ylabel("MSE ratio to random")
for ax in axes[-1]:
    ax.set_xlabel("benchmarks run, $k$")
for ax in axes.flat[n:]:
    ax.axis("off")
leg_ax = axes.flat[n] if n < nrow * ncol else fig
kw = dict(frameon=False, fontsize=8, title="selection vs random", title_fontsize=8)
if n < nrow * ncol:
    leg_ax.legend([handles[s] for s in sels if s in handles], [style.SEL_NAME[s] for s in sels if s in handles],
                  loc="center left", **kw)
else:
    fig.legend([handles[s] for s in sels if s in handles], [style.SEL_NAME[s] for s in sels if s in handles],
               loc="lower center", ncol=len(sels), **kw)
fig.tight_layout(pad=0.3, w_pad=0.6, h_pad=0.6)
fig.savefig(a.out)
style.provenance(a.repo, a.out, files, f"experiment={a.experiment}, predictor={a.predictor}, metric=mse_std_ratio; " + "; ".join(notes))

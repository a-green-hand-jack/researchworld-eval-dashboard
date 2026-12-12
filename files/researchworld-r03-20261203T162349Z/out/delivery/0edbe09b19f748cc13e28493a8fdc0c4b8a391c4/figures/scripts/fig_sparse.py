"""Fig. sparse (claim C3 on a sparse matrix): paired MSE ratio vs random selection on the full sparse MTEB matrix.

usage: python fig_sparse.py EXPERIMENT_REPO OUT_PDF [--predictor fa]
Reads results/paired_gap_mteb_sparse.csv (comparison == 'selector', metric == 'mse_std_ratio'), experiments
'random+tgt0.3' (random held-out models) and 'group+tgt0.3' (held-out model families). Ratio > 1: worse than random.
Global orderings (greedy A-optimal, pivoted QR, empirical-covariance greedy) are scored on the benchmarks each model has
observed; 'greedy A-opt. (per model)' designs among the benchmarks the model has observed. Bands: 95% bootstrap over held-out models.
"""
import argparse, os, sys
import pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

ap = argparse.ArgumentParser()
ap.add_argument("repo"); ap.add_argument("out")
ap.add_argument("--predictor", default="fa"); ap.add_argument("--selectors", default="greedyA_avail,greedyA_fa,greedyA_emp,pivqr,medoids")
a = ap.parse_args()
style.apply()
f = os.path.join(a.repo, "results", "paired_gap_mteb_sparse.csv")
t = pd.read_csv(f)
t = t[(t.comparison == "selector") & (t.metric == "mse_std_ratio")]
sels = a.selectors.split(",")
fig, axes = plt.subplots(1, 2, figsize=(5.5, 2.5), sharey=True)
handles, notes = {}, []
for ax, (e, title) in zip(axes, (("random+tgt0.3", "random held-out models"), ("group+tgt0.3", "held-out model families"))):
    for s in sels:
        u = t[(t.experiment == e) & (t.method_a == f"{s}|{a.predictor}") & (t.method_b == f"random|{a.predictor}")].sort_values("k")
        if not len(u):
            continue
        col = style.SEL_COLOR[s]
        handles[s], = ax.plot(u.k, u.gap, "-", color=col, marker=style.SEL_MARK[s], ms=2.8, lw=1.2)
        ax.fill_between(u.k, u.ci_lo, u.ci_hi, color=col, alpha=0.12, lw=0)
    ax.axhline(1, color="0.2", lw=0.9)
    style.logk_axis(ax, t.k.max()); ax.set_ylim(0.6, 2.1); ax.set_title(title)
    ax.set_xlabel("benchmarks run, $k$")
    notes.append(f"{e}: n_heldout_models={int(t[t.experiment == e].n_heldout_models.max())}")
axes[0].set_ylabel("MSE ratio to random")
fig.legend([handles[s] for s in sels if s in handles], [style.SEL_NAME[s] for s in sels if s in handles], loc="lower center",
           ncol=3, frameon=False, handlelength=1.8, columnspacing=1.0, bbox_to_anchor=(0.5, -0.02))
fig.tight_layout(pad=0.3, w_pad=0.6, rect=(0, 0.2, 1, 1))
fig.savefig(a.out)
style.provenance(a.repo, a.out, ["paired_gap_mteb_sparse.csv"], f"dataset=mteb_sparse (all observed cells, 428 models), predictor={a.predictor}, targets random 30% fixed per fold, 3 seeds; " + "; ".join(notes))

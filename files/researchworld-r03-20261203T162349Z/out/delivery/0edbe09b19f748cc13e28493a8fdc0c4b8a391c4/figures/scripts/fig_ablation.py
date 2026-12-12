"""Fig. ablation (claim C6): held-out error vs k when one design choice of the FA predictor is varied: rank, ridge, number of
historical models M, number of benchmarks N. One panel per choice, one line per setting, random selection.

usage: python fig_ablation.py EXPERIMENT_REPO OUT_PDF [--dataset mteb_eng_v2] [--selector random]
Reads results/ablations_<dataset>.csv (settings) and curves_<dataset>.csv (reference run, 'random+tgt0.3', FA predictor with
its default hyper-parameters, drawn in black).
"""
import argparse, os, sys
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

ap = argparse.ArgumentParser()
ap.add_argument("repo"); ap.add_argument("out")
ap.add_argument("--dataset", default="mteb_eng_v2"); ap.add_argument("--selector", default="random")
ap.add_argument("--metric", default="rmse_std")
a = ap.parse_args()
style.apply()
res = os.path.join(a.repo, "results")
ab = pd.read_csv(os.path.join(res, f"ablations_{a.dataset}.csv"))
ref = pd.read_csv(os.path.join(res, f"curves_{a.dataset}.csv"))
ref = ref[(ref.experiment == "random+tgt0.3")]
ab = pd.concat([ab, ref.assign(experiment_kind="ref")])
ab = ab[(ab.metric == a.metric) & (ab.selector == a.selector) & (ab.k > 0)]
# (experiment kind, varied column, title, predictor the setting belongs to)
panels = [("ablation_rank", "fixed_rank", "rank $R$\n(FA predictor)", "fa"), ("ablation_ridge", "fixed_tau", "ridge penalty $\\tau$\n(ridge predictor)", "ridge"),
          ("ablation_M", "M_train", "historical models $M$\n(FA predictor)", "fa"), ("ablation_N", "N_bench", "benchmarks $N$\n(FA predictor)", "fa")]
fig, axes = plt.subplots(1, 4, figsize=(5.5, 2.4), sharey=True)
notes = []
for ax, (kind, col, title, pred) in zip(axes, panels):
    fmt = "{:g}"
    u = ab[(ab.experiment_kind == kind) & (ab.predictor == pred)]
    vals = sorted(u[col].dropna().unique())
    cm = plt.get_cmap("viridis")(np.linspace(0.05, 0.85, max(len(vals), 1)))
    for c, v in zip(cm, vals):
        w = u[u[col] == v].sort_values("k")
        ax.plot(w.k, w.value, "-", color=c, lw=1.1, label=fmt.format(v))
        ax.fill_between(w.k, w.ci_lo, w.ci_hi, color=c, alpha=0.10, lw=0)
    r = ab[(ab.experiment_kind == "ref") & (ab.predictor == pred)].sort_values("k")
    ax.plot(r.k, r.value, "-", color="k", lw=1.3, label="default")
    ax.set_title(title, fontsize=8, wrap=True); style.logk_axis(ax, u.k.max() if len(u) else 30)
    ax.set_xlabel("$k$"); ax.legend(frameon=False, ncol=2, handlelength=1.6, columnspacing=0.8, labelspacing=0.2, borderpad=0.1, loc="upper center", bbox_to_anchor=(0.5, -0.40))
    notes.append(f"{kind}: settings={vals}, n_seeds={int(u.n_seeds.min()) if len(u) else 0}-{int(u.n_seeds.max()) if len(u) else 0}")
axes[0].set_ylabel("held-out RMSE (std. units)"); axes[0].set_ylim(0, None)
fig.tight_layout(pad=0.3, w_pad=0.4)
fig.savefig(a.out)
style.provenance(a.repo, a.out, [f"ablations_{a.dataset}.csv", f"curves_{a.dataset}.csv"],
                 f"dataset={a.dataset}, selector={a.selector}, FA / ridge predictor per panel, metric={a.metric}; " + "; ".join(notes))

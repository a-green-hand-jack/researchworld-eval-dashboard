"""Fig. 2: predictors compared (same selected set, same held-out models), RMSE vs k, selection = random (left cols) and
empirical-greedy (right). One panel per suite for random selection; summary of relative gain over the factor model.
usage: fig2_predictors.py TAG PROTOCOL -> figures/fig2_predictors_<PROTOCOL>_<TAG>.pdf, results/tables/predictors_<PROTOCOL>_<TAG>.csv"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from common import *
import warnings; warnings.filterwarnings("ignore")
TAG, PROTO = sys.argv[1], sys.argv[2]
PRED = {"mean": ("benchmark mean", "#000000", None, "--"), "avg": ("1-factor (avg score)", "#CC79A7", "v", "-"),
        "knn": ("kNN", "#009E73", "s", "-"), "rf": ("random forest", "#56B4E9", "P", "-"),
        "ridge": ("ridge (per target)", "#E69F00", "X", "-"), "fa": ("factor model (FA)", "#D55E00", "*", "-"),
        "ens": ("ensemble (FA+ridge+kNN+RF)", "#0072B2", "D", "-")}
SELS = ["random", "emp"]
rows = []
for s in SUITES:
    d = load(s, PROTO, TAG)
    if d is None: continue
    models, fams = suite_models(d); B = Boot(models, fams, B=1000)
    for sel in SELS:
        for p in PRED:
            if p == "mean":
                sub = d[(d.selector == "none") & (d.predictor == "mean")]
            else:
                sub = d[(d.selector == sel) & (d.predictor == p)]
            for k in sorted(sub.k.unique()):
                v = per_model(d, "none" if p == "mean" else sel, p, k).reindex(models).values
                if np.isnan(v).all(): continue
                pt, lo, hi = B.ci(v, tf=np.sqrt)
                rows.append(dict(suite=s, selector=sel, predictor=p, k=k, rmse=pt, lo=lo, hi=hi))
df = pd.DataFrame(rows); df.to_csv(os.path.join(TAB, f"predictors_{PROTO}_{TAG}.csv"), index=False)
nrow = 3; ncol = 3
fig, axes = plt.subplots(nrow, ncol, figsize=(5.5, 5.0))
for ax, s in zip(axes.ravel(), SUITES):
    x = df[(df.suite == s) & (df.selector == "random")]
    if x.empty: ax.set_visible(False); continue
    for p, (lab, col, mk, ls) in PRED.items():
        y = x[x.predictor == p].sort_values("k")
        ax.plot(y.k, y.rmse, color=col, marker=mk, ls=ls, label=lab)
    ax.set_xscale("log"); ax.set_title(LABEL[s] + " (random S)", fontsize=6.5)
    ax.set_xticks([1, 2, 4, 8, 16, 32]); ax.set_xticklabels([1, 2, 4, 8, 16, 32]); ax.set_xlim(0.85, x.k.max() * 1.15)
for ax in axes[-1]: ax.set_xlabel("benchmarks run, k")
for ax in axes[:, 0]: ax.set_ylabel("RMSE (train-sd units)")
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.01))
fig.tight_layout(rect=(0, 0.07, 1, 1))
fig.savefig(os.path.join(FIG, f"fig2_predictors_{PROTO}_{TAG}.pdf"))
print("wrote fig2")

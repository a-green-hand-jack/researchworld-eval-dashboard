"""Fig. 3: paired MSE difference FA minus {ridge, kNN, trees}, positive = FA worse.

Random S: e1_{A,E}_fa_vs_methods.csv (all k, CI over held-out models).
A-opt-comp S: e1_{A,E}_fa_vs_methods_aoptcomp.csv, if experiment-repo has delivered it
(requested in experiment-repo#4); the panel is drawn without that curve otherwise.
"""
import os
from common import *

METH = {"ridge": ("#009E73", "s", "ridge"), "knn": ("#D55E00", "^", "kNN"), "trees": ("#0072B2", "o", "trees")}

fig, axes = plt.subplots(1, 2, figsize=(FULL_W, 2.5), sharey=True, layout="constrained")
have2 = True
for ax, blk in zip(axes, "AE"):
    ax.axhline(0, color="black", lw=0.8)
    f1 = read(f"e1_{blk}_fa_vs_methods.csv")
    f2name = f"e1_{blk}_fa_vs_methods_aoptcomp.csv"
    f2 = read(f2name) if os.path.exists(os.path.join(AGG, f2name)) else None
    have2 &= f2 is not None
    for m, (c, mk, lab) in METH.items():
        x = f1[f1.method == m].sort_values("k")
        ax.fill_between(x.k, x.lo, x.hi, color=c, alpha=0.15, lw=0)
        ax.plot(x.k, x.fa_minus_method, color=c, marker=mk, ms=3.2, ls="-", lw=1.0)
        if f2 is not None:
            y = f2[f2.method == m].sort_values("k")
            ax.errorbar(y.k, y.fa_minus_method, yerr=[y.fa_minus_method - y.lo, y.hi - y.fa_minus_method],
                        color=c, marker=mk, mfc="white", ms=3.2, ls="--", lw=1.0, capsize=1.5, elinewidth=0.6)
    logk_axis(ax, f1.k)
    ax.set_xlabel("benchmarks run, $k$")
    ax.set_title(f"block {blk}", fontsize=8.5)
axes[0].set_ylabel("MSE(FA) $-$ MSE(method)\n(positive: FA worse)")
from matplotlib.lines import Line2D
h = [Line2D([], [], color=c, marker=mk, ms=3.5, lw=1.0, label=lab) for c, mk, lab in METH.values()]
h.append(Line2D([], [], color="k", ls="-", lw=1.0, label="random $S$ (band: 95% CI)"))
if have2:
    h.append(Line2D([], [], color="k", ls="--", marker="o", mfc="white", ms=3.5, lw=1.0, label="A-opt-comp $S$"))
fig.legend(handles=h, loc="outside lower center", ncol=5, handlelength=2.0, columnspacing=1.0)
save(fig, "fig_inference")

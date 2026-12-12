"""F5 (E6): relative bias of the regression GATE when the analyst's graph has missing edges (left) or spurious edges (right); ER, d=10."""
import numpy as np
from common import *

setup()
c = cells("E6")
c = pick(c, graph="er", est="reg_frac")
fig, axes = plt.subplots(1, 2, figsize=(FULL, 2.3), sharey=True)
GM = [(0.5, "#56B4E9"), (1.0, "#0072B2"), (2.0, "#003A5C")]
panels = [("drop", [0.0, 0.1, 0.2, 0.4, 0.6], "fraction of true edges removed", {0.0: "none", 0.1: "0.1/0", 0.2: "0.2/0", 0.4: "0.4/0", 0.6: "0.6/0"}),
          ("add", [0.0, 0.1, 0.25, 0.5], "fraction of spurious edges added", {0.0: "none", 0.1: "0/0.1", 0.25: "0/0.25", 0.5: "0/0.5"})]
for ax, (kind, xs, xl, key) in zip(axes, panels):
    for shape, ls, mk in [("frac", "-", "o"), ("sat", "--", "s")]:
        for gm, col in GM:
            r = [pick(c, o_shape=shape, o_gamma=gm, graph_err=key[x]).iloc[0] for x in xs]
            ax.errorbar(xs, [q.rbias for q in r], yerr=[1.96 * q.bias_se / abs(q.tau) for q in r], color=col, ls=ls, marker=mk, ms=3, lw=1, capsize=1.5,
                        label=None)
    ax.axhline(0, color="0.5", lw=0.6); ax.set_xlabel(xl, fontsize=7.5)
axes[0].set_ylabel("relative bias")
from matplotlib.lines import Line2D
h = [Line2D([], [], color=col, lw=1.2) for _, col in GM] + [Line2D([], [], color="0.3", ls="-", marker="o", ms=3), Line2D([], [], color="0.3", ls="--", marker="s", ms=3)]
l = [rf"$\gamma={g}$" for g, _ in GM] + ["fraction outcome", "saturating outcome"]
fig.tight_layout(w_pad=1.0, rect=(0, 0.1, 1, 1))
fig.legend(h, l, loc="lower center", ncol=5, frameon=False, fontsize=6.5, columnspacing=1.0)
save(fig, "F5_graph_error")

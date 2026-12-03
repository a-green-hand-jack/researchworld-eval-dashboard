"""F7: the leverage greedy and pivoted QR at working rank r = 2, 3, 5, 8 against random on the common targets: difference in
RMSE (selector minus random), mean over 5 seeds with the min-max over seeds, against k. Data: results/selector_sweep_summary.csv.
Not a confidence interval (five seeds); outside the declared primary family."""
import sys
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from style import setup, panel_label, FULL, PRED

RES, OUT = sys.argv[1], sys.argv[2]
d = pd.read_csv(f"{RES}/selector_sweep_summary.csv")
RS = {2: ("#E69F00", "o"), 3: ("#56B4E9", "s"), 5: ("#009E73", "^"), 8: ("#D55E00", "D")}
NAMES = {"aopt": "leverage greedy (unregularised)", "pivqr": "pivoted QR"}
setup()
fig, axs = plt.subplots(2, 2, figsize=(FULL, 3.7), sharex=True, sharey="row", gridspec_kw=dict(wspace=0.08, hspace=0.18))
for i, pred in enumerate(["ridge", "knn"]):
    for j, sel in enumerate(["aopt", "pivqr"]):
        ax = axs[i][j]
        ax.axhline(0, color="#333333", lw=0.7)
        for r, (col, mk) in RS.items():
            s = d[(d.selector == f"{sel}_r{r}") & (d.predictor == pred) & (d.k <= 20)].sort_values("k")
            ax.fill_between(s.k, s.diff_min, s.diff_max, color=col, alpha=0.12, lw=0)
            ax.plot(s.k, s.diff_mean, color=col, marker=mk, ms=2.8, lw=1.0)
            ax.axvline(r, color=col, lw=0.6, ls=(0, (1, 2)), ymax=0.06)
        ax.set_xscale("log"); ax.set_xticks([1, 2, 3, 5, 8, 12, 20]); ax.set_xticklabels([1, 2, 3, 5, 8, 12, 20]); ax.minorticks_off()
        ax.set_xlim(0.85, 22)
        if i == 0:
            ax.set_title(f"({'ab'[j]}) {NAMES[sel]}", loc="center", fontsize=8, pad=2)
        else:
            ax.set_xlabel("revealed tasks $k$"); ax.set_title(f"({'cd'[j]})", loc="left", fontsize=8, pad=-9, x=0.0)
    axs[i][0].set_ylabel(f"{PRED[pred]}: RMSE vs random")
h = [Line2D([], [], color=c, marker=m, ms=3, lw=1.0, label=f"$r={r}$") for r, (c, m) in RS.items()]
fig.legend(handles=h, loc="lower center", ncol=4, bbox_to_anchor=(0.5, 0.95), columnspacing=1.4, handletextpad=0.4, title=None)
fig.savefig(OUT, bbox_inches="tight", pad_inches=0.02)

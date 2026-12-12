"""FA1 (appendix): Open LLM block, selector minus matched random, k <= 4. Data: results/matched_olb_grouped_pt.csv.
Difference in squared error (normalised-score scale) on each benchmark's matched target; line = mean over benchmarks,
dots = single benchmarks. k = 5 is not shown (one benchmark unrevealed: the matched random set is the selector's own)."""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from style import setup, panel_label, FULL, SEL, PRED

RES, OUT = sys.argv[1], sys.argv[2]
o = pd.read_csv(f"{RES}/matched_olb_grouped_pt.csv")
o = o[o.k <= 4]
setup()
fig, axs = plt.subplots(1, 2, figsize=(FULL, 2.4), sharey=True, gridspec_kw=dict(wspace=0.08))
off = {"facility": -0.15, "kmedoids": -0.05, "pivqr": 0.05, "aopt": 0.15}
for ax, pred, lab in zip(axs, ["ridge", "knn"], "ab"):
    ax.axhline(0, color="black", lw=0.8, ls=(0, (1, 1)))
    for sel in ["facility", "kmedoids", "pivqr", "aopt"]:
        t = o[(o.selector == sel) & (o.predictor == pred)]
        st = SEL[sel]
        ax.scatter(t.k + off[sel] + 0.0 * t.k, t.sq_err_diff_vs_matched_random, s=5, color=st["color"], alpha=0.35, lw=0)
        m = t.groupby("k").sq_err_diff_vs_matched_random.mean()
        ax.plot(m.index + off[sel], m.values, color=st["color"], ls=st["ls"], marker=st["marker"], ms=3.8, label=st["label"])
    ax.set_xticks([1, 2, 3, 4]); ax.set_xlabel("revealed benchmarks $k$"); ax.set_title(PRED[pred], fontsize=8, pad=2)
    panel_label(ax, f"({lab})")
axs[0].set_ylabel("squared error vs matched random")
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=4, handlelength=2.4, columnspacing=1.2, bbox_to_anchor=(0.54, 1.0))
fig.subplots_adjust(left=0.1, right=0.99, bottom=0.17, top=0.83)
fig.savefig(OUT)

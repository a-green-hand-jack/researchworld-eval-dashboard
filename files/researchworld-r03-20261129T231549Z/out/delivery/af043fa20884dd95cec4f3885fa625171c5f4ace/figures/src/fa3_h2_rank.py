"""FA3: rank sensitivity of the H2 selectors: S1 (Bayesian greedy) minus random at k = 1, 2, 3, S2 (history-CV greedy) minus random and minus
facility at k = 8, 12, 20, with the pipeline fixed at r = 3, 5 and at the family's r = 8; 95% bootstrap CI over 95 models. A robustness check,
not a Holm family. Data: results/h2_rsens_summary.csv."""
import sys
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from style import setup, FULL

RES, OUT = sys.argv[1], sys.argv[2]
d = pd.read_csv(f"{RES}/h2_rsens_summary.csv")
d["r"] = d["rank"].str.extract(r"r = (\d)")[0].astype(int)
RS = {3: ("#56B4E9", "s"), 5: ("#009E73", "^"), 8: ("#D55E00", "D")}
PRED = [("fa", "factor-analysis"), ("ridge", "ridge"), ("knn", "kNN")]
ROWS = [("S1", "random", [1, 2, 3], "Bayesian greedy $-$ random"),
        ("S2", "random", [8, 12, 20], "history-CV greedy $-$ random"),
        ("S2", "facility", [8, 12, 20], "history-CV greedy $-$ facility")]
setup()
fig, axs = plt.subplots(3, 3, figsize=(FULL, 4.6), sharey="row", gridspec_kw=dict(wspace=0.1, hspace=0.5))
for i, (sel, ref, ks, name) in enumerate(ROWS):
    for j, (pred, pname) in enumerate(PRED):
        ax = axs[i][j]
        ax.axhline(0, color="#333333", lw=0.7)
        for q, (r, (col, mk)) in enumerate(RS.items()):
            for m, k in enumerate(ks):
                v = d[(d.selector == sel) & (d.r == r) & (d.reference == ref) & (d.predictor == pred) & (d.k == k)]
                assert len(v) == 1
                v = v.iloc[0]
                x = m + (q - 1) * 0.22
                ax.plot([x, x], [v.ci_lo, v.ci_hi], color=col, lw=1.0, solid_capstyle="butt")
                ax.plot([x], [v.mean_diff], marker=mk, ms=3.4, color=col, ls="none")
        ax.set_xticks(range(3)); ax.set_xticklabels(ks); ax.set_xlim(-0.5, 2.5)
        ax.set_xlabel("revealed tasks $k$")
        if i == 0:
            ax.set_title(f"({'abc'[j]}) {pname}", fontsize=8, pad=3)
        if j == 0:
            ax.set_ylabel("RMSE minus reference")
        else:
            ax.tick_params(labelleft=False)
    axs[i][2].text(1.03, 0.5, name, transform=axs[i][2].transAxes, rotation=90, va="center", ha="left", fontsize=7.5)
h = [Line2D([], [], color=c, marker=m, ms=3.4, lw=1.0, label=f"$r={r}$" + (" (family)" if r == 8 else "")) for r, (c, m) in RS.items()]
fig.legend(handles=h, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.925), columnspacing=1.6, handletextpad=0.4)
fig.savefig(OUT, bbox_inches="tight", pad_inches=0.03)

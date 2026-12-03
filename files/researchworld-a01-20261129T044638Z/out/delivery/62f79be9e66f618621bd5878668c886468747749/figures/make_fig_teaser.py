"""Fig. 1: one real target (HELM MMLU, official rank 5 = Claude 3 Opus), own-leader mode. For each rule, the plans the developer can
afford as the per-task cap B grows: breadth k/m (fewest tasks raised under cap B) against depth (least total points under cap B).
Input: results/e1/e1_helm_<rule>_own.csv (columns K@B, depth@B, Bstar)."""
import re
import numpy as np, pandas as pd
from style import *

RULE5 = ["mean", "median", "plural", "borda", "min"]
TARGET_RANK, B_MARK, M = 5, 5, 57
fig, ax = plt.subplots(figsize=(W, 2.0))
rows = []
for r in RULE5:
    d = pd.read_csv(f"{RES}/e1/e1_helm_{r}_own.csv"); row = d[d.official_rank == TARGET_RANK].iloc[0]
    Bs = sorted(float(c[2:]) for c in d.columns if re.fullmatch(r"K@[\d.]+", c))
    pts = [(B, row[f"K@{B:g}"], row[f"depth@{B:g}"]) for B in Bs if np.isfinite(row[f"K@{B:g}"]) and row[f"depth@{B:g}"] > 0]
    Bv, k, dep = map(np.array, zip(*pts))
    ax.plot(k / M, dep, color=COLOR[r], ls=LS[r], marker=MARK[r], ms=3.5, zorder=3)
    if B_MARK in Bv:
        i = list(Bv).index(B_MARK); ax.plot([k[i] / M], [dep[i]], marker=MARK[r], ms=8, mfc="white", mec=COLOR[r], mew=1.4, zorder=4)
    rows += [dict(rule=r, B=b, K=kk, depth=dd, Bstar=row.Bstar) for b, kk, dd in pts]
    # label at the cheapest-breadth end
    off = {"mean": (0, 7), "borda": (0, 8), "min": (-5, 0), "median": (-5, 0), "plural": (-5, 0)}[r]
    ax.annotate(LABEL[r], (k.min() / M, dep[np.argmin(k)]), xytext=off, textcoords="offset points", fontsize=7.5, color=COLOR[r],
                va="center", ha="right" if off[0] < 0 else "left")
# mean: large B ends at 4 tasks, small B needs many tasks -> say so on the plot
d = pd.read_csv(f"{RES}/e1/e1_helm_mean_own.csv"); row = d[d.official_rank == TARGET_RANK].iloc[0]
ax.annotate(f"mean: infeasible for $B<{row.Bstar:.1f}$", (0.3, 150), xytext=(0.35, 330), fontsize=7, textcoords="data",
            arrowprops=dict(arrowstyle="-", lw=0.5), va="center", ha="left", color="0.25") if False else None
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(0.02, 1.0); ax.set_ylim(2.5, 350)
ax.set_xticks([0.02, 0.05, 0.1, 0.2, 0.5, 1.0]); ax.set_xticklabels(["0.02", "0.05", "0.1", "0.2", "0.5", "1"]); ax.minorticks_off()
ax.set_xlabel("breadth: share of the 57 subjects raised, $k/m$"); ax.set_ylabel("depth: total points")
ax.plot([], [], marker="o", ms=7, mfc="white", mec="k", mew=1.4, ls="none", label=f"cap $B={B_MARK}$ points per subject")
ax.plot([], [], marker="o", ms=3.5, color="k", ls="-", label="caps $B$ from 2 to 100 points")
ax.legend(loc="lower right", handletextpad=0.3, fontsize=7)
ax.grid(lw=0.3, color="0.88")
fig.subplots_adjust(left=0.1, right=0.97, top=0.97, bottom=0.2)
save(fig, "fig_teaser")
pd.DataFrame(rows).to_csv("/tmp/teaser_points.csv", index=False)
print(pd.DataFrame(rows).round(2).to_string())

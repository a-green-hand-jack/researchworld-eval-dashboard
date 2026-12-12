"""Fig. 2: price of first place vs per-task cap B, per rule, over official ranks 2-30 (own-leader mode), HELM and OLLB sub-tasks.
Top: median breadth k/m among targets feasible at B; bottom: median depth (total points) among feasible targets with 95% cluster-bootstrap CI.
Open markers (not connected, no band): fewer than half of the targets are feasible at that B, so the median describes a minority.
Input: results/summary/e3_price_vs_B.csv; m from results/summary/e1_price_table.csv."""
import numpy as np, pandas as pd
from style import *

d = pd.read_csv(f"{SUM}/e3_price_vs_B.csv"); pt = pd.read_csv(f"{SUM}/e1_price_table.csv")
m = pt.drop_duplicates("board").set_index("board").m
boards = ["helm", "olb_sub"]
fig, axs = plt.subplots(2, 2, figsize=(W, 2.9), sharex=True)
for j, b in enumerate(boards):
    for r in RULES:
        x = d[(d.board == b) & (d.rule == r)].sort_values("B_points"); x = x[x.K_med.notna() & (x.depth_med > 0)]
        if x.empty: continue
        lw = 0.9 if r in ("zmean", "geo") else 1.3
        open_ = (x.share_infeasible > 0.5).values
        for i, (ax, col) in enumerate(zip(axs[:, j], ["K_med", "depth_med"])):
            y = x[col] / m[b] if i == 0 else x[col]
            ax.plot(x.B_points[~open_], y[~open_], color=COLOR[r], ls=LS[r], lw=lw, zorder=3)
            ax.plot(x.B_points[~open_], y[~open_], color=COLOR[r], marker=MARK[r], ms=3.3, ls="none", zorder=4)
            ax.plot(x.B_points[open_], y[open_], color=COLOR[r], marker=MARK[r], ms=3.3, mfc="white", mew=0.7, ls="none", zorder=4)
            if i == 1 and x.depth_lo.notna().any() and r not in ("zmean", "geo"):
                ax.fill_between(x.B_points[~open_], x.depth_lo[~open_], x.depth_hi[~open_], color=COLOR[r], alpha=0.12, lw=0, zorder=1)
    axs[0, j].set_title(BOARD[b], fontsize=8)
    axs[1, j].set_xlabel("per-task cap $B$ (points)")
    for ax in axs[:, j]:
        ax.set_xscale("log"); ax.set_xticks([1, 2, 5, 10, 20, 50, 100]); ax.set_xticklabels(["1", "2", "5", "10", "20", "50", "100"])
        ax.minorticks_off(); ax.grid(lw=0.3, color="0.88")
    axs[0, j].set_yscale("log"); axs[1, j].set_yscale("log")
    axs[0, j].set_ylim(0.012, 1.1); axs[0, j].set_yticks([0.02, 0.05, 0.1, 0.2, 0.5, 1]); axs[0, j].set_yticklabels(["0.02", "0.05", "0.1", "0.2", "0.5", "1"])
axs[1, 0].set_ylim(0.3, 800); axs[1, 1].set_ylim(0.3, 800)
axs[0, 0].set_ylabel("breadth $k/m$"); axs[1, 0].set_ylabel("depth (total points)")
for ax in axs[:, 1]: ax.set_ylabel("")
h = [plt.Line2D([], [], color=COLOR[r], ls=LS[r], marker=MARK[r], ms=3.5, lw=1.1) for r in RULES]
fig.legend(h, [LABEL[r] for r in RULES], loc="upper center", ncol=8, columnspacing=0.9, handlelength=1.8, handletextpad=0.3, bbox_to_anchor=(0.5, 1.0))
fig.subplots_adjust(left=0.1, right=0.99, top=0.85, bottom=0.12, hspace=0.12, wspace=0.18)
save(fig, "fig_frontiers")

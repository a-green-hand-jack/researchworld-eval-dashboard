"""Fig. 4. (a,b) median breadth k/m vs cap B/B0 on one grid (B0 = median minimal feasible cap of the mean family on that board), own-leader mode,
official ranks 2-30 (curve drawn where at least half of the targets are feasible); markers on the top strip: median B_x/B0 of each count rule, shown only where B_x exists for more than half of the targets
(where the count rule becomes cheaper in breadth than the mean); band: B_plaus (90th percentile of observed fine-tune gains) for all parents
(left edge) and parents >30B (right edge). (c) paired depth ratios between rule pairs (geometric mean of depth(A)/depth(B), 95% cluster CI), per board,
own incumbent (filled) and common incumbent (open); right of 1 means B is cheaper.
Inputs: results/summary/r6b_breadth_curves.csv, r6c_Bx_vs_Bplaus.csv, e1_pairwise_rules.csv, e1_pairwise_rules_common.csv."""
import numpy as np, pandas as pd
from matplotlib.gridspec import GridSpec
from style import *

RULE6 = ["mean", "median", "min", "plural", "borda", "copeland"]
curves = pd.read_csv(f"{SUM}/r6b_breadth_curves.csv"); bx = pd.read_csv(f"{SUM}/r6c_Bx_vs_Bplaus.csv")
fig = plt.figure(figsize=(W, 2.9))
gs = GridSpec(2, 2, figure=fig, width_ratios=[1.0, 0.82], left=0.085, right=0.985, top=0.80, bottom=0.13, hspace=0.62, wspace=0.62)
for i, b in enumerate(["helm", "olb_sub"]):
    ax = fig.add_subplot(gs[i, 0]); c = curves[(curves["mode"] == "own") & (curves.board == b) & np.isfinite(curves.B_over_B0)]
    B0 = float((c.B / c.B_over_B0).median())
    pl = bx[(bx.board == b) & (bx["mode"] == "own")].groupby("bucket").B_plaus_points.first()
    ax.axvspan(pl["all"] / B0, pl[">30B"] / B0, color="0.85", lw=0, zorder=0)
    ax.axvline(1, color="0.35", lw=0.7, ls=(0, (2, 2)), zorder=1)
    st = ax.inset_axes([0, 1.04, 1, 0.13], sharex=ax); st.set_yticks([]); st.set_ylim(0, 1)
    for sp in ("left", "right", "top", "bottom"): st.spines[sp].set_visible(False)
    st.tick_params(labelbottom=False, bottom=False); st.text(-0.02, 0.5, "$B_x$", transform=st.transAxes, fontsize=7.5, ha="right", va="center")
    for r in RULE6:
        x = c[(c.rule == r) & (c.feasible_share >= 0.5) & (c.kfrac_median > 0)].sort_values("B")
        if x.empty: continue
        ax.plot(x.B_over_B0, x.kfrac_median, color=COLOR[r], ls=LS[r], marker=MARK[r], ms=3, lw=1.1, zorder=3)
        v = bx[(bx.board == b) & (bx["mode"] == "own") & (bx.count_rule == {"plural": "plural"}.get(r, r)) & (bx.bucket == "all")]
        if len(v) and np.isfinite(v.median_Bx_over_B0.iloc[0]) and v.share_Bx_never.iloc[0] < 0.5:
            st.plot([v.median_Bx_over_B0.iloc[0]], [0.5], marker=MARK[r], ms=4.5, color=COLOR[r], ls="none", zorder=5, mfc="white", mew=1)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(0.5, 10); ax.set_ylim(0.012, 1.0)
    ax.set_xticks([0.5, 1, 2, 5, 10]); ax.set_xticklabels(["0.5", "1", "2", "5", "10"]); ax.minorticks_off()
    ax.set_yticks([0.02, 0.05, 0.1, 0.2, 0.5, 1]); ax.set_yticklabels(["0.02", "0.05", "0.1", "0.2", "0.5", "1"]); ax.grid(lw=0.3, color="0.88")
    ax.text(0.0, 1.22, f"({chr(97+i)}) {BOARD[b]}, $B_0={B0:.1f}$ pts", transform=ax.transAxes, fontsize=7.5, va="bottom")
    ax.set_ylabel("breadth $k/m$"); ax.text(1.03, 0.02, "$B_0$", transform=ax.get_xaxis_transform(), fontsize=7, color="0.3", va="bottom")
    if i == 1: ax.set_xlabel("cap relative to $B_0$: $B/B_0$")
    else: ax.tick_params(labelbottom=False)
# (c) forest
ax = fig.add_subplot(gs[:, 1]); ax.text(0.0, 1.02, "(c) paired depth ratios", transform=ax.transAxes, fontsize=7.5, va="bottom")
PAIRS = [("mean", "median"), ("mean", "borda"), ("median", "min"), ("median", "plural"), ("min", "plural"), ("plural", "copeland")]
own = pd.read_csv(f"{SUM}/e1_pairwise_rules.csv"); com = pd.read_csv(f"{SUM}/e1_pairwise_rules_common.csv")
BM = {"helm": "o", "olb_norm": "s", "olb_sub": "^"}; BSH = {"helm": "HELM", "olb_norm": "OLB-6", "olb_sub": "OLB-40"}
y = 0; yt, yl = [], []
for A, B in PAIRS:
    for b in ["helm", "olb_norm", "olb_sub"]:
        for df, filled, dy in ((own, True, 0.13), (com, False, -0.13)):
            r = df[(df.board == b) & (df.A == A) & (df.B == B)]
            if r.empty: continue
            r = r.iloc[0]
            ax.plot([np.exp(r.lo), np.exp(r.hi)], [y + dy] * 2, color="0.25", lw=0.8, zorder=2)
            ax.plot([np.exp(r.mean_log_ratio)], [y + dy], marker=BM[b], ms=3.6, color="0.15", mfc="0.15" if filled else "white", mew=0.8, ls="none", zorder=3)
        y -= 1
    yt.append(y + 2); yl.append(f"{LABEL[A]} / {LABEL[B]}"); y -= 0.6
ax.axvline(1, color="0.35", lw=0.7); ax.set_xscale("log"); ax.set_xlim(0.02, 700)
ax.set_xticks([0.1, 1, 10, 100]); ax.set_xticklabels(["0.1", "1", "10", "100"]); ax.minorticks_off()
ax.set_yticks(yt); ax.set_yticklabels(yl); ax.tick_params(axis="y", length=0, pad=1); ax.spines["left"].set_visible(False)
ax.set_xlabel("depth ratio A / B  (>1: B cheaper)"); ax.set_ylim(y + 0.2, 0.8); ax.grid(axis="x", lw=0.3, color="0.88")
# legends
h = [plt.Line2D([], [], color=COLOR[r], ls=LS[r], marker=MARK[r], ms=3.5, lw=1.1) for r in RULE6]
fig.legend(h, [LABEL[r] for r in RULE6], loc="upper left", ncol=3, columnspacing=0.9, handlelength=1.8, handletextpad=0.3, bbox_to_anchor=(0.12, 1.0), fontsize=7, labelspacing=0.25)
hh = [plt.Line2D([], [], marker=BM[b], ms=3.6, color="0.15", ls="none") for b in BM] + [plt.Line2D([], [], marker="o", ms=3.6, color="0.15", mfc="white", ls="none")]
fig.legend(hh, ["HELM", "OLB-6", "OLB-40", "common (open)"], loc="upper right", ncol=2, fontsize=7, bbox_to_anchor=(1.0, 0.99), handletextpad=0.2, labelspacing=0.25, columnspacing=0.8)
save(fig, "fig_breadth_vs_B")

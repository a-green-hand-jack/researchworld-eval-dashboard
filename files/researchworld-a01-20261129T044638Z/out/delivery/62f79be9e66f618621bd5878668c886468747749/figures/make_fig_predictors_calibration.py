"""Fig. 5. (a) Held-out R^2 of log price (depth in sigma units) for the rules whose price is not an exact function of the gap, per rule:
in-board leave-one-family-out (3 boards) and cross-board (fit on one board, test on another; up to 6 pairs); gap alone (filled) vs gap + shape
features (open). Values below -1 are drawn at the left edge as '<': 38 of the 120 points, all of them cross-board (lofo points are never cut);
the extremes reach about -7e4 (Copeland, gap+shape), so the cut hides how far below zero the cross-board fits fall. The mean family is exact (R^2 = 1) and not shown.
(b) Observed per-task gains of fine-tuned models over their base, 90th percentile by parent-size bucket (grey: the six benchmarks; black diamond: pooled
B_plaus with 95% bootstrap CI over bases), against the cap grid B in {2,5,10,20} points (dotted).
Inputs: results/summary/e4_predictors.csv, calibration_bplaus.csv; results/calibration_gains.csv."""
import numpy as np, pandas as pd
from style import *

fig, (ax, bx) = plt.subplots(1, 2, figsize=(W, 2.55), gridspec_kw=dict(width_ratios=[1.0, 0.95], wspace=0.55, left=0.12, right=0.99, top=0.9, bottom=0.27))
e = pd.read_csv(f"{SUM}/e4_predictors.csv")
RR = ["median", "min", "zmean", "geo", "borda", "copeland", "plural"]
XL = -1.0
_n = ((e.r2 < XL) & e.rule.isin(RR)).sum(); print(f"cut at R^2 < {XL}: {_n} points, kinds {sorted(e[(e.r2 < XL) & e.rule.isin(RR)].kind.unique())}")
y0 = 0; yt, yl = [], []
for r in RR:
    for kind, dy in (("lofo", 0.0), ("cross-board", -1.0)):
        for feat, filled, off in (("gap", True, 0.14), ("gap+shape", False, -0.14)):
            v = e[(e.rule == r) & (e.kind == kind) & (e.features == feat)].r2.values
            v = np.array(v, float); inb = v >= XL
            ax.plot(v[inb], [y0 + dy + off] * inb.sum(), marker="^" if kind == "lofo" else "o", ms=3.4, ls="none", color=COLOR[r], mfc=COLOR[r] if filled else "white", mew=0.8, zorder=3)
            if (~inb).any(): ax.plot([XL] * (~inb).sum(), [y0 + dy + off] * (~inb).sum(), marker="<", ms=3.6, ls="none", color=COLOR[r], mfc=COLOR[r] if filled else "white", mew=0.8, clip_on=False)
    yt.append(y0 - 0.5); yl.append(LABEL[r]); y0 -= 2.6
ax.axvline(0, color="0.4", lw=0.6); ax.axvline(1, color="0.4", lw=0.6, ls=":")
ax.set_xlim(XL - 0.05, 1.05); ax.set_ylim(y0 + 1.2, 1.0); ax.set_yticks(yt); ax.set_yticklabels(yl); ax.tick_params(axis="y", length=0)
ax.spines["left"].set_visible(False); ax.set_xlabel("held-out $R^2$ of log price"); ax.grid(axis="x", lw=0.3, color="0.88")
ax.text(0.0, 1.03, "(a) predicting price from the gap", transform=ax.transAxes, fontsize=7.5)
h = [plt.Line2D([], [], marker="s", ms=3.4, ls="none", color="0.2"), plt.Line2D([], [], marker="s", ms=3.4, ls="none", color="0.2", mfc="white"),
     plt.Line2D([], [], marker="^", ms=3.4, ls="none", color="0.2"), plt.Line2D([], [], marker="o", ms=3.4, ls="none", color="0.2")]
fig.legend(h, ["gap only", "gap + shape", "in-board (upper row)", "cross-board (lower row)"], loc="lower left", fontsize=7, ncol=2, bbox_to_anchor=(0.0, -0.01), handletextpad=0.2, labelspacing=0.2, columnspacing=0.8)
# (b)
g = pd.read_csv(f"{RES}/calibration_gains.csv"); bp = pd.read_csv(f"{SUM}/calibration_bplaus.csv"); bp = bp[bp.unit == "points"].set_index("bucket")
BK = ["<3B", "3-10B", "10-30B", ">30B"]; TASKS = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
for B in (2, 5, 10, 20): bx.axvline(B, color="0.55", lw=0.7, ls=":", zorder=1)
for i, k in enumerate(BK):
    yy = -i
    s = g[g.bucket == k].set_index("task")
    for t in TASKS:
        bx.plot([s.loc[t, "p90"]], [yy], marker="o", ms=3, color="0.6", mfc="0.75", mew=0.4, ls="none", zorder=2)
    bx.plot([bp.loc[k, "ci_lo"], bp.loc[k, "ci_hi"]], [yy - 0.28] * 2, color="k", lw=1.0, zorder=3)
    bx.plot([bp.loc[k, "p90_base_weighted"]], [yy - 0.28], marker="D", ms=4, color="k", ls="none", zorder=4)
    bx.text(s.loc["IFEval", "p90"] + 1.2, yy + 0.02, "IFEval", fontsize=6.5, color="0.35", va="center")
bx.set_yticks([-i for i in range(4)]); bx.set_yticklabels([f"{k}\n({int(bp.loc[k, 'n_pairs'])} pairs, {int(bp.loc[k, 'n_bases'])} bases)" for k in BK], fontsize=7)
bx.tick_params(axis="y", length=0); bx.spines["left"].set_visible(False); bx.set_ylim(-3.6, 0.6); bx.set_xlim(0, 75)
bx.set_xlabel("90th-percentile gain over base (points)"); bx.grid(axis="x", lw=0.3, color="0.9")
bx.text(0.0, 1.03, "(b) observed gains vs the cap grid", transform=bx.transAxes, fontsize=7.5)
hb = [plt.Line2D([], [], marker="o", ms=3, ls="none", color="0.6", mfc="0.75"), plt.Line2D([], [], marker="D", ms=4, ls="none", color="k"), plt.Line2D([], [], color="0.55", ls=":", lw=0.9)]
fig.legend(hb, ["one benchmark", "$B_{plaus}$ (pooled)", "cap $B$ = 2, 5, 10, 20"], loc="lower right", fontsize=7, ncol=2, bbox_to_anchor=(1.0, -0.01), handletextpad=0.2, labelspacing=0.2, columnspacing=0.8)
save(fig, "fig_predictors_calibration")

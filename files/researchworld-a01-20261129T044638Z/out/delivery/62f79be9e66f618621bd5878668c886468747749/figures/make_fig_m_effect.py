"""Fig. m_effect (C4, headline): the m-effect on the same models.
Row 1: breadth-fraction ratio (rule group / mean family) vs m, at several stated per-task caps B (HELM subject subsets, band = 95% bootstrap
over subset draws; open markers: fewer than half of the targets are feasible under every rule of the group and the mean, which
is the set the capped ratios use); OLLB 6 benchmarks -> ~40 sub-tasks (free caps, 95% family-cluster bootstrap over targets) overlaid as diamonds.
Row 2: depth per task vs m per rule (free caps; HELM band = bootstrap over draws, m=57 is the one full board, no band), and OLLB at two levels.
Inputs: summary/e2_helm_subsets/{r4_ratio_by_m_B,depth_per_task_by_m}.csv, summary/{r4_olb_levels_ratio_ci,r4_olb_levels_depth}.csv"""
import os
import numpy as np, pandas as pd
from matplotlib.lines import Line2D
import style as S
from style import plt

H = S.SUM + "/e2_helm_subsets/"
ratio = pd.read_csv(H + "r4_ratio_by_m_B.csv", dtype={"B": str})
dpt = pd.read_csv(H + "depth_per_task_by_m.csv", dtype={"B": str})
olr = pd.read_csv(S.SUM + "/r4_olb_levels_ratio_ci.csv")
old = pd.read_csv(S.SUM + "/r4_olb_levels_depth.csv")

BS = ["free", "20", "10", "5", "2"]   # drawn from slack to tight
BCOL = {"free": "#000000", "20": "#3f007d", "10": "#6a51a3", "5": "#8f86c4", "2": "#b3aedb"}
BMK = {"free": "o", "20": "s", "10": "^", "5": "D", "2": "v"}
BLAB = {"free": "free", "20": "20", "10": "10", "5": "5", "2": "2"}
GROUPS = [("median_type", "median-type rules"), ("min", "min"), ("borda", "Borda")]
OLCOL = "#D55E00"

fig = plt.figure(figsize=(S.W, 3.75))
gs = fig.add_gridspec(2, 3, left=0.105, right=0.995, top=0.865, bottom=0.10, wspace=0.42, hspace=0.62)

for j, (g, title) in enumerate(GROUPS):
    ax = fig.add_subplot(gs[0, j])
    ax.axhline(1.0, color="0.55", lw=0.6, zorder=0)
    for B in BS:
        d = ratio[(ratio.group == g) & (ratio.B == B)].sort_values("m")
        ok = d.n_draws >= 10
        ax.plot(d.m, d.ratio, color=BCOL[B], lw=1.0 if B != "free" else 1.5, zorder=3)
        # open marker where fewer than half of the targets are feasible under every rule of the group and the mean (capped ratios use only those)
        for part, filled in ((d[d.share_all_feasible >= 0.5], True), (d[d.share_all_feasible < 0.5], False)):
            ax.plot(part.m, part.ratio, color=BCOL[B], marker=BMK[B], ms=3, ls="none", mfc=BCOL[B] if filled else "white", mew=0.8, zorder=3)
        dd = d[ok]
        ax.fill_between(dd.m, dd.lo, dd.hi, color=BCOL[B], alpha=0.18, lw=0, zorder=2)
    o = olr[(olr.group == g) & (olr.stat == "K_frac_ratio_mean")].set_index("level")
    xs = [6, 40]; ys = [o.loc["benchmark_m6", "est"], o.loc["subtask_m40", "est"]]
    lo = [o.loc[l, "lo"] for l in ("benchmark_m6", "subtask_m40")]; hi = [o.loc[l, "hi"] for l in ("benchmark_m6", "subtask_m40")]
    ax.errorbar([x * 1.06 for x in xs], ys, yerr=[np.array(ys) - lo, np.array(hi) - ys], color=OLCOL, marker="D", ms=4, mfc="white", mew=1.0,
                lw=1.0, ls=(0, (2, 1.5)), capsize=1.5, elinewidth=0.8, zorder=4)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xticks([3, 10, 57]); ax.set_xticklabels(["3", "10", "57"]); ax.minorticks_off()
    ax.set_yticks([0.1, 0.2, 0.5, 1, 2, 5]); ax.set_yticklabels(["0.1", "0.2", "0.5", "1", "2", "5"])
    ax.set_ylim(0.075, 6.5); ax.set_xlim(2.5, 70)
    ax.set_title(title, fontsize=7.5, loc="left", pad=2)
    ax.set_xlabel("$m$ (tasks)", labelpad=1)
    if j == 0:
        ax.set_ylabel("breadth-fraction ratio\n(rule group / mean family)", labelpad=1)
        S.panel_tag(ax, "(a)")
ax = fig.axes[0]

# (b) HELM depth per task vs m, free caps
axb = fig.add_subplot(gs[1, :2])
for r in ["mean", "zmean", "borda", "copeland", "plural", "min", "median"]:
    d = dpt[(dpt.rule == r) & (dpt.B == "free")].sort_values("m")
    dd = d[d.n_draws >= 10]
    axb.plot(d.m, d.median_dpt, color=S.COLOR[r], marker=S.MARK[r], ms=3.2, lw=1.2, ls=S.LS[r], zorder=3)
    axb.fill_between(dd.m, dd.lo, dd.hi, color=S.COLOR[r], alpha=0.18, lw=0, zorder=2)
axb.set_xscale("log"); axb.set_yscale("log")
axb.set_xticks([3, 6, 10, 20, 40, 57]); axb.set_xticklabels(["3", "6", "10", "20", "40", "57"]); axb.minorticks_off()
axb.set_yticks([0.05, 0.1, 0.5, 1, 3]); axb.set_yticklabels(["0.05", "0.1", "0.5", "1", "3"])
axb.set_ylim(0.033, 4.5); axb.set_xlim(2.5, 70)
axb.set_xlabel("$m$ (HELM subjects drawn at random)", labelpad=1)
axb.set_ylabel("depth per task (points)", labelpad=1)
axb.set_title("HELM, free caps", fontsize=7.5, loc="left", pad=2)
S.panel_tag(axb, "(b)")
for r, dy in [("mean", 1.0), ("zmean", 1.0), ("borda", 1.0), ("copeland", 1.0), ("plural", 0.62), ("min", 1.6), ("median", 1.0)]:
    y = dpt[(dpt.rule == r) & (dpt.B == "free") & (dpt.m == 57)].median_dpt.iloc[0]
    axb.text(62, y * dy, S.LABEL[r], color=S.COLOR[r] if r not in ("zmean",) else "0.35", fontsize=6.8, va="center", ha="left", clip_on=False)

# (c) OLLB depth per task at the two levels
axc = fig.add_subplot(gs[1, 2])
for r in ["mean", "zmean", "borda", "copeland", "plural", "min", "median"]:
    d = old[(old.rule == r) & (old.stat == "depth_per_task_median")].set_index("level")
    xs = [0, 1]; lv = ["benchmark_m6", "subtask_m40"]
    ys = [d.loc[l, "est"] for l in lv]; lo = np.array(ys) - [d.loc[l, "lo"] for l in lv]; hi = np.array([d.loc[l, "hi"] for l in lv]) - ys
    off = (["mean", "zmean", "borda", "copeland", "plural", "min", "median"].index(r) - 3) * 0.035
    axc.errorbar(np.array(xs) + off, ys, yerr=[lo, hi], color=S.COLOR[r], marker=S.MARK[r], ms=3.2, lw=1.2, ls=S.LS[r], capsize=1.2, elinewidth=0.7)
axc.set_yscale("log"); axc.set_xlim(-0.35, 1.35); axc.set_xticks([0, 1]); axc.set_xticklabels(["6 bench-\nmarks", "$\\approx$40\nsub-tasks"])
axc.set_yticks([0.1, 0.5, 1, 3]); axc.set_yticklabels(["0.1", "0.5", "1", "3"]); axc.minorticks_off(); axc.set_ylim(0.04, 7)
axc.set_title("OLB, free caps", fontsize=7.5, loc="left", pad=2)
S.panel_tag(axc, "(c)")

# legends
hB = [Line2D([], [], color=BCOL[B], marker=BMK[B], ms=3.2, lw=1.2 if B != "free" else 1.6) for B in BS]
lab = ["$B$ = free", "20", "10", "5", "2 pts"]
hS = Line2D([], [], color="0.3", marker="o", mfc="white", ms=3.2, ls="none")
hO = Line2D([], [], color=OLCOL, marker="D", mfc="white", ms=4, lw=1.0, ls=(0, (2, 1.5)))
fig.legend(hB + [hS, hO], lab + ["open: < half of targets feasible", "OLB-6 $\\to$ OLB-40 (free caps)"], loc="upper center", ncol=4, bbox_to_anchor=(0.54, 1.0), fontsize=7,
           handlelength=1.6, columnspacing=0.9, handletextpad=0.4, frameon=False)
S.save(fig, "fig_m_effect")

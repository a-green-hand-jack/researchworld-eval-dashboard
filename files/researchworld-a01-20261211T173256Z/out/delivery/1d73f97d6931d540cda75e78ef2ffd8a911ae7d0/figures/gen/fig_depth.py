"""Paper slot fig_depth (claims C2, C5, C9): how much cheaper in total points than the mean is each rule, and how much does targeting save.
(a) Paired ratio price(mean) / price(rule) at B = 100 (budget not binding): geometric mean over targets with the cluster-bootstrap CI of the
analysis, per board; hollow markers: HELM against the five official top rivals for every rule (common incumbents). (b) Targeting multiplier,
cheapest uniform boost / optimal targeted plan, median and quartiles over targets, at B = 100.
Inputs: analysis/e1_{helm,helm_common5,olb6,olb_fine}_ratio.csv, analysis/multiplier.csv (filter common = the board's R1 target set). Usage: fig_depth.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
import style; from style import *
from data import *

out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
B = 100.0
ratio = lambda b: rd(res, os.path.join("analysis", f"e1_{b}_ratio.csv")).query("B == @B").set_index("rule")
ORDER = ["plurality", "median", "min", "copeland", "micro", "borda"]
boards = [("HELM", ["helm", "helm_common5"]), ("OLLB, 6 benchmarks", ["olb6"]), ("OLLB, 37 sub-tasks", ["olb_fine"])]
fig = plt.figure(figsize=(FULL, 2.15), layout="constrained")
gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1, 1.05])
axs = [fig.add_subplot(gs[0, i]) for i in range(3)]; axd = fig.add_subplot(gs[0, 3])
rows = []
for ax, (ttl, srcs) in zip(axs, boards):
    ax.axvline(1, color="0.4", lw=0.7)
    for si, src in enumerate(srcs):
        d = ratio(src); off = (-0.14 if si == 0 else 0.14) if len(srcs) > 1 else 0
        for i, r in enumerate(ORDER):
            if r not in d.index: continue
            x = d.loc[r]; y = i + off; filled = si == 0
            ax.plot(np.exp(-np.array([x.hi, x.lo])), [y, y], color=RULES[r][1], lw=1.2)
            ax.plot(np.exp(-x.mean_log_ratio), y, marker=RULES[r][3], color=RULES[r][1], mfc=RULES[r][1] if filled else "white", ls="none", ms=4)
            if filled and x.n_feas_frac < 0.995: ax.text(np.exp(-x.lo) * 1.2, y, "%d%%" % round(100 * x.n_feas_frac), fontsize=FS, va="center", color="0.25")
            rows.append(dict(board=src, rule=r, B=B, n=int(x.n), feasible_both=x.n_feas_frac, times_fewer=np.exp(-x.mean_log_ratio), lo=np.exp(-x.hi), hi=np.exp(-x.lo)))
    ax.set_xscale("log"); ax.set_xlim(0.8, 700); ax.set_title(ttl, fontsize=FS); ax.grid(axis="y", lw=0); ax.minorticks_off()
    ax.set_xticks([1, 10, 100]); ax.set_xticklabels(["1", "10", "100"]); ax.set_ylim(len(ORDER) - 0.4, -0.6)
    ax.set_xlabel("times fewer points than mean")
axs[0].set_yticks(range(len(ORDER))); axs[0].set_yticklabels([rl(r) for r in ORDER])
for ax in axs[1:]: ax.set_yticks(range(len(ORDER))); ax.set_yticklabels([])
# (b) targeting multiplier at B = 100
rows2 = []
mu = rd(res, os.path.join("analysis", "multiplier.csv")); mu = mu[(mu["filter"] == "common") & np.isclose(mu.B, B)]
for j, (src, nm, mk) in enumerate([("helm", "HELM", "o"), ("olb6", "OLLB-6", "s"), ("olb_fine", "OLLB-37", "^")]):
    for i, r in enumerate(ORDER + ["mean"]):
        g = mu[(mu.board == src) & (mu.rule == r)]
        if g.empty: continue
        g = g.iloc[0]; y = i + (j - 1) * 0.22
        axd.plot([g.q25, g.q75], [y, y], color=RULES[r][1], lw=1.1)
        axd.plot(g["median"], y, marker=mk, color=RULES[r][1], mfc=RULES[r][1] if j == 0 else "white", ms=3.8, ls="none")
        rows2.append(dict(board=nm, rule=r, n_targets=int(g.n_targets), n_feasible=int(g.n_feasible), feasible_share=g.feasible_share, q25=g.q25, median=g["median"], q75=g.q75))
axd.set_xscale("log"); axd.set_yticks(range(len(ORDER) + 1)); axd.set_yticklabels([rl(r) for r in ORDER + ["mean"]]); axd.set_ylim(len(ORDER) + 0.6, -0.6)
axd.grid(axis="y", lw=0); axd.minorticks_off(); axd.set_xticks([1, 10, 100]); axd.set_xticklabels(["1", "10", "100"])
axd.set_xlabel("uniform / targeted points"); axd.set_title("targeting multiplier", fontsize=FS)
for mk, mf, nm in [("o", True, "HELM"), ("s", False, "OLLB-6"), ("^", False, "OLLB-37")]:
    axd.plot([], [], ls="none", marker=mk, color="0.3", mfc="0.3" if mf else "white", ms=3.8, label=nm)
axd.legend(loc="lower right", handletextpad=0.1, borderpad=0.1, labelspacing=0.15)
panel_label(axs[0], "(a)", dx=-0.02); panel_label(axd, "(b)", dx=-0.02)
save(fig, os.path.join(out, "fig_depth.pdf"))
pd.DataFrame(rows).to_csv(os.path.join(out, "fig_depth_a.csv"), index=False); pd.DataFrame(rows2).to_csv(os.path.join(out, "fig_depth_b.csv"), index=False)
json.dump({"B": B, "targets": "official top 30 (HELM E1: all targets still ranked <= 30)", **provenance(res)}, open(os.path.join(out, "fig_depth.json"), "w"), indent=1)

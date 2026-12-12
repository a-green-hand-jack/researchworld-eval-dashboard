"""Fig. 4 (claims C2, C3): paired price ratio rule / mean (depth at fixed B = 20, same target on the same board) with the
cluster-bootstrap CI of the analysis, per board; HELM also with the common-incumbent control (hollow). Percentages mark the share
of targets for which first place is feasible under both rules when it is below 100%.
Inputs: analysis/e1_{helm,helm_common5,olb6,olb_fine}_ratio.csv. Usage: fig4_forest.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import style; from style import *
from data import *

out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
B = 20.0
ld = lambda b: rd(res, os.path.join("analysis", f"e1_{b}_ratio.csv")).query("B == @B")
boards = [("HELM MMLU ($m{=}57$)", [("helm", True), ("helm_common5", False)]), ("OLLB, 6 benchmarks", [("olb6", True)]), ("OLLB, 37 sub-tasks", [("olb_fine", True)])]
RULES_ORDER = ["borda", "copeland", "median", "min", "plurality", "micro"]
fig, axs = plt.subplots(1, 3, figsize=(FULL, 1.9), layout="constrained", sharey=True, sharex=True)
rows = []
for ax, (ttl, srcs) in zip(axs, boards):
    ax.axvline(1, color="0.4", lw=0.7)
    for si, (src, filled) in enumerate(srcs):
        d = ld(src).set_index("rule"); off = (0.13 if si == 0 else -0.13) if len(srcs) > 1 else 0
        for i, r in enumerate(RULES_ORDER):
            if r not in d.index: continue
            x = d.loc[r]; y = i + off
            ax.plot(np.exp([x.lo, x.hi]), [y, y], color=RULES[r][1], lw=1.2)
            ax.plot(np.exp(x.mean_log_ratio), y, marker=RULES[r][3], color=RULES[r][1], mfc=RULES[r][1] if filled else "white", ls="none", ms=4)
            if x.n_feas_frac < 0.995: ax.text(np.exp(x.hi) * 1.25, y, "%d%%" % round(100 * x.n_feas_frac), fontsize=FS, va="center", color="0.25")
            rows.append(dict(board=src, rule=r, B=B, n=x.n, feasible_both=x.n_feas_frac, ratio=np.exp(x.mean_log_ratio), lo=np.exp(x.lo), hi=np.exp(x.hi)))
    ax.set_xscale("log"); ax.set_title(ttl, fontsize=FS); ax.set_xlim(1.5e-3, 3); ax.grid(axis="y", lw=0)
    ax.set_xticks([1e-3, 1e-2, 1e-1, 1]); ax.set_xticklabels(["0.001", "0.01", "0.1", "1"]); ax.minorticks_off()
    ax.set_xlabel("geometric-mean price ratio to the mean ($\\times$)")
axs[0].set_yticks(range(len(RULES_ORDER))); axs[0].set_yticklabels([rl(r) for r in RULES_ORDER]); axs[0].invert_yaxis()
h = [plt.Line2D([], [], ls="none", marker="o", color="0.3", ms=4), plt.Line2D([], [], ls="none", marker="o", mfc="white", color="0.3", ms=4)]
fig.legend(h, ["own incumbent (rule's own leader)", "common incumbents (five official rivals)"], loc="outside lower center", ncol=2, handletextpad=0.2, columnspacing=2)
for a_, s in zip(axs, "abc"): panel_label(a_, "(%s)" % s, dx=-0.02)
save(fig, os.path.join(out, "fig4_forest.pdf"))
pd.DataFrame(rows).to_csv(os.path.join(out, "fig4_forest.csv"), index=False)
json.dump({"B": B, **provenance(res)}, open(os.path.join(out, "fig4_forest.json"), "w"), indent=1)

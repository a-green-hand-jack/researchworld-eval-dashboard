"""Appendix candidate fig_calib_reach (claim C8): what realistic boosts make feasible.
Share of the top-30 targets that can reach first place on OLLB-6 when each benchmark's reach is score + the 90th (99th) percentile gain, per rule.
Inputs: analysis/calib_reach_summary.csv. Usage: fig_calib.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
import style; from style import *
from data import *

out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
rc = rd(res, os.path.join("analysis", "calib_reach_summary.csv"))
fig, b = plt.subplots(figsize=(COL, 1.9), layout="constrained")
ORDER = ["mean", "borda", "plurality", "median", "copeland", "min"]
for k, (Q, mf) in enumerate([(0.9, "full"), (0.99, "none")]):
    for i, r in enumerate(ORDER):
        x = rc[(rc.rule == r) & np.isclose(rc.q, Q)].iloc[0]; y = i + (k - 0.5) * 0.28
        b.plot(x.feasible_share, y, marker=RULES[r][3], color=RULES[r][1], mfc=RULES[r][1] if k == 0 else "white", ms=4.2, ls="none")
        b.plot([0, x.feasible_share], [y, y], color=RULES[r][1], lw=0.8)
b.set_yticks(range(len(ORDER))); b.set_yticklabels([rl(r) for r in ORDER]); b.set_ylim(len(ORDER) - 0.4, -0.6); b.set_xlim(0, 1.03); b.grid(axis="y", lw=0)
b.set_xlabel("share of targets that can reach first place")
b.plot([], [], ls="none", marker="o", color="0.3", ms=4, label="reach = score + 90th pct. gain"); b.plot([], [], ls="none", marker="o", mfc="white", mec="0.3", ms=4, label="reach = score + 99th pct. gain")
b.legend(loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=1, handletextpad=0.1, borderpad=0.1, labelspacing=0.15)
save(fig, os.path.join(out, "fig_calib_reach.pdf"))
rc.to_csv(os.path.join(out, "fig_calib_reach.csv"), index=False)
json.dump(provenance(res), open(os.path.join(out, "fig_calib_reach.json"), "w"), indent=1)

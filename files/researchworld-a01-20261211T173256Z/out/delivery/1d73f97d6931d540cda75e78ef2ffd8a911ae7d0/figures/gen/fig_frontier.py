"""Fig. "frontier" (paper slot fig_frontier, claim C1): one real target on HELM MMLU, the breadth-depth frontier D(k) under five rules.
Target: the model at official rank TARGET_RANK (fixed in advance, not picked for its look). Input: results/e3_helm.csv, e1_helm.csv.
Usage: fig_frontier.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
import style; from style import *
from data import *

TARGET_RANK, B, M = 15, 20.0, 57
RULES_SHOWN = ["mean", "borda", "median", "plurality", "min"]
out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
e1 = rd(res, "e1_helm.csv"); e3 = rd(res, "e3_helm.csv")
tgt = e1[e1.off_rank == TARGET_RANK].target.iloc[0]
d = e3[(e3.target == tgt) & (e3.B == B)]
fig, ax = plt.subplots(figsize=(COL, 2.1), layout="constrained")
for r in RULES_SHOWN:
    g = d[d.rule == r].sort_values("k"); g = g[np.isfinite(g.depth)]
    if g.empty: continue
    k, y = g.k.values, g.depth.values
    ax.step(np.r_[k, M], np.r_[y, y[-1]], where="post", **sty(r, marker=False))
    ax.plot(k[0], y[0], ls="none", marker=RULES[r][3], color=RULES[r][1], ms=4.2, zorder=5)   # marker: least breadth k*
    above = r in ("mean", "borda", "min")
    ax.text(k[0] + 1.5, y[0] * (1.08 if above else 0.93), rl(r), color=RULES[r][1], va="bottom" if above else "top", ha="left", fontsize=FS)
ax.set_yscale("log"); ax.set_ylim(9, 700); ax.set_xlim(0, M + 1)
ax.set_xlabel(r"tasks boosted, $k$ (of $m{=}57$ subjects)")
ax.set_ylabel("least total boost (points)")
ax.set_yticks([10, 30, 100, 300]); ax.set_yticklabels(["10", "30", "100", "300"])
save(fig, os.path.join(out, "fig_frontier.pdf"))
json.dump({"target": tgt, "off_rank": TARGET_RANK, "B": B, "m": M, **provenance(res)}, open(os.path.join(out, "fig_frontier.json"), "w"), indent=1)

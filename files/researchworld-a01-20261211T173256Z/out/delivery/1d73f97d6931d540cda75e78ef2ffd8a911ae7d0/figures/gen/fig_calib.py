"""Paper slot fig_calib (claim C8): how large is a boost in practice? 90th percentile of the observed gain of a fine-tune over its parent on each
Open LLM Leaderboard benchmark (normalised points), by parent-size bucket, with the base-model-cluster bootstrap CI of the analysis.
Vertical lines: the B grid of the price runs. Input: calib_quantiles.csv. Usage: fig_calib.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
import sys, os; import style; from style import *
from data import *

out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
q = rd(res, "calib_quantiles.csv"); Q = 0.9
benches = ["IFEval", "MATH Lvl 5", "BBH", "MUSR", "MMLU-PRO", "GPQA"]
strata = ["size=<=3B", "size=3-9B", "size=9-20B", "size=20-40B", "size=>40B"]
lab = {"size=<=3B": r"$\leq$3B", "size=3-9B": "3--9B", "size=9-20B": "9--20B", "size=20-40B": "20--40B", "size=>40B": r"$>$40B"}
cols = ["#C6DBEF", "#9ECAE1", "#4292C6", "#2171B5", "#08306B"]       # sequential in parent size
fig, ax = plt.subplots(figsize=(COL, 2.55), layout="constrained")
for B in [2, 5, 10, 20, 50, 100]: ax.axvline(B, color="0.75", lw=0.5, zorder=0)
for i, b in enumerate(benches):
    for j, s in enumerate(strata):
        r = q[(q.bench == b) & (q.stratum == s) & np.isclose(q.q, Q)].iloc[0]; y = i + (j - 2) * 0.13
        ax.plot([r.lo, r.hi], [y, y], color=cols[j], lw=0.9); ax.plot(r.gain, y, "o", color=cols[j], ms=2.6, mec="0.2", mew=0.3, label=lab[s] if i == 0 else None)
ax.set_xscale("symlog", linthresh=1, linscale=0.4); ax.set_xlim(-4, 110); ax.set_xticks([0, 1, 2, 5, 10, 20, 50, 100]); ax.set_xticklabels(["0", "1", "2", "5", "10", "20", "50", "100"])
ax.set_yticks(range(len(benches))); ax.set_yticklabels(benches); ax.invert_yaxis(); ax.grid(False)
ax.set_xlabel("90th percentile of the fine-tune gain over its parent (points)")
ax.legend(title="parent size", title_fontsize=FS, loc="lower right", handletextpad=0.1, borderpad=0.1, labelspacing=0.15)
save(fig, os.path.join(out, "fig_calib.pdf"))
n = q[(q.bench == "IFEval") & np.isclose(q.q, Q)][["stratum", "n", "n_bases"]]; n.to_csv(os.path.join(out, "fig_calib_counts.csv"), index=False)
json.dump({"quantile": Q, **provenance(res)}, open(os.path.join(out, "fig_calib.json"), "w"), indent=1)

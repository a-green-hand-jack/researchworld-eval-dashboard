"""Paper slot fig_confidence (claim C10, experiment E6): the price of confidence on HELM, one column.
(a) per rule: median points of the cheapest plan on the noiseless board (open marker) and of the cheapest plan whose Monte Carlo P(first) >= 0.95
under binomial sampling noise (filled marker), quartiles over targets as bars (filled markers use only targets that reach 0.95);
(b) the paired per-target ratio of the two (analysis/e6_summary.csv: median and quartiles over targets that reach 0.95 with a noiseless plan costing more than 0.01 points);
the number of targets (reaching 0.95 / all) for which a plan with P(first) >= 0.95 exists within the search ceiling (margin multiplier c <= 6 or reach) is in the row label.
Inputs: e6_helm.csv (per target x rule), cross-checked against analysis/e6_summary.csv. Usage: fig_confidence.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
import style; from style import *
from data import *

out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
e = rd(res, "e6_helm.csv"); s = rd(res, os.path.join("analysis", "e6_summary.csv")).set_index("rule")
ORDER = ["plurality", "min", "median", "mean", "borda"]
fig, (ax, rt) = plt.subplots(1, 2, figsize=(COL, 1.95), layout="constrained", gridspec_kw=dict(width_ratios=[1.25, 1.0]), sharey=True)
rows = []
for i, r in enumerate(ORDER):
    g = e[e.rule == r]; d0 = g.depth_c0.values; d95 = g.depth_95.dropna().values
    assert abs(np.median(d0) - s.loc[r, "median_depth_noiseless"]) < 1e-3 and abs(np.median(d95) - s.loc[r, "median_depth_95"]) < 1e-3
    q0, q95 = np.quantile(d0, [.25, .5, .75]), np.quantile(d95, [.25, .5, .75])
    ax.plot([q0[0], q0[2]], [i - 0.12] * 2, color=RULES[r][1], lw=1.0); ax.plot(q0[1], i - 0.12, marker=RULES[r][3], mfc="white", mec=RULES[r][1], color=RULES[r][1], ms=4, ls="none")
    ax.plot([q95[0], q95[2]], [i + 0.12] * 2, color=RULES[r][1], lw=1.0); ax.plot(q95[1], i + 0.12, marker=RULES[r][3], color=RULES[r][1], ms=4, ls="none")
    x = s.loc[r]; npair = int(x.n_paired_95)
    rt.plot([x.ratio_depth_95_q25, x.ratio_depth_95_q75], [i] * 2, color=RULES[r][1], lw=1.0); rt.plot(x.ratio_depth_95_median, i, marker=RULES[r][3], color=RULES[r][1], ms=4, ls="none")
    if npair < 5: rt.text(x.ratio_depth_95_median * 0.8, i, "$n{=}%d$" % npair, fontsize=FS, va="center", ha="right")
    share = len(d95) / len(g)
    rows.append(dict(rule=r, n_targets=len(g), n_reach95=len(d95), share_reach95=share, noiseless_q25=q0[0], noiseless_median=q0[1], noiseless_q75=q0[2], conf95_q25=q95[0], conf95_median=q95[1], conf95_q75=q95[2],
                     n_paired95=npair, ratio95_q25=x.ratio_depth_95_q25, ratio95_median=x.ratio_depth_95_median, ratio95_q75=x.ratio_depth_95_q75))
ax.set_xscale("log"); ax.minorticks_off(); ax.set_xlim(7, 900); ax.set_xticks([10, 30, 100, 300]); ax.set_xticklabels(["10", "30", "100", "300"])
NR = {r: (int(s.loc[r, "n_reach_95"]), int(s.loc[r, "n"])) for r in ORDER}
ax.set_yticks(range(len(ORDER))); ax.set_yticklabels(["%s  %d/%d" % ((rl(r),) + NR[r]) for r in ORDER]); ax.set_ylim(len(ORDER) - 0.5, -0.6); ax.grid(axis="y", lw=0)
ax.set_xlabel("points of the cheapest plan"); panel_label(ax, "a")
rt.set_xscale("log"); rt.minorticks_off(); rt.set_xlim(1, 60); rt.set_xticks([1, 3, 10, 30]); rt.set_xticklabels(["1", "3", "10", "30"]); rt.axvline(1, color="0.6", lw=0.5, zorder=0); rt.grid(axis="y", lw=0)
rt.set_xlabel("ratio, 0.95 / noiseless"); panel_label(rt, "b"); rt.tick_params(axis="y", length=0)
h = [plt.Line2D([], [], ls="none", marker="o", mfc="white", mec="0.3", ms=4), plt.Line2D([], [], ls="none", marker="o", color="0.3", ms=4)]
fig.legend(h, ["noiseless plan (all targets)", r"$P(\mathrm{first})\geq 0.95$ (targets reaching it)"], loc="outside upper center", ncol=1, handletextpad=0.1, labelspacing=0.15)
save(fig, os.path.join(out, "fig_confidence.pdf"))
pd.DataFrame(rows).to_csv(os.path.join(out, "fig_confidence.csv"), index=False)
json.dump(provenance(res), open(os.path.join(out, "fig_confidence.json"), "w"), indent=1)

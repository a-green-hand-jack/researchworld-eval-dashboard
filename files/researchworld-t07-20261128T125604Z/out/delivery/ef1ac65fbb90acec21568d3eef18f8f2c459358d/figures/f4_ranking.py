"""F4: ranking: Kendall tau_b of a method minus that of uniform sampling (the noise floor) at the same k, per split group.
usage: f4_ranking.py RESULTS_DIR OUT.pdf
Reads rank_sets.parquet (per draw Kendall tau_b of the estimated ranking of a target set) and pooled_rank.csv (floor level, printed in the panels).
Per (benchmark, split, fold): mean over draws of the method minus mean over draws of srs/plain (same draws, common random numbers);
per benchmark: mean over its units; pooled: unweighted mean over benchmarks, band = +-1.96 s.e. over benchmarks (heavy lines only).
top-25% overlap is not drawn (the Outline asks for Kendall)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent / "common"))
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style

res, out = pathlib.Path(sys.argv[1]), sys.argv[2]
style.apply()
FLOOR = "srs/plain"
HEAVY = ["ney/ridge-diff", "cf5/ridge-xf", "ney/plain"]
sty = {**style.METHOD_STYLE, **style.MB_STYLE}
ROUNDS = HEAVY + style.LIGHT
rs = pd.read_parquet(res / "rank_sets.parquet", columns=["bench", "split", "fold", "k", "group", "method", "kendall"])
rs = rs[rs.group.isin(style.SPLITS) & rs.method.isin(ROUNDS + [FLOOR])]
u = rs.groupby(["bench", "split", "fold", "group", "method", "k"], as_index=False).kendall.mean()
fl = u[u.method == FLOOR].drop(columns="method").rename(columns={"kendall": "floor"})
d = u[u.method != FLOOR].merge(fl, on=["bench", "split", "fold", "group", "k"])
d["delta"] = d.kendall - d.floor
b = d.groupby(["group", "method", "k", "bench"], as_index=False).delta.mean()
P = b.groupby(["group", "method", "k"]).delta.agg(["mean", "std", "count"]).reset_index()
P["se"] = P["std"] / np.sqrt(P["count"])
pr = pd.read_csv(res / "pooled_rank.csv")
fig, axes = plt.subplots(1, 4, figsize=(style.fig_width(1.0), 2.35), sharey=True, gridspec_kw=dict(wspace=0.08))
for j, g in enumerate(style.SPLITS):
    ax = axes[j]
    ax.axhline(0, color="k", lw=1.0, zorder=2)
    for m in style.LIGHT:
        x = P[(P.group == g) & (P.method == m)].sort_values("k"); st = sty[m]
        ax.plot(x.k, x["mean"], color=st["color"], marker=st["marker"], ls=st["ls"], ms=2.6, lw=0.8, alpha=0.75, zorder=3)
    for m in HEAVY:
        x = P[(P.group == g) & (P.method == m)].sort_values("k"); st = sty[m]
        ax.fill_between(x.k, x["mean"] - 1.96 * x.se, x["mean"] + 1.96 * x.se, color=st["color"], alpha=0.15, lw=0, zorder=2.5)
        ax.plot(x.k, x["mean"], color=st["color"], marker=st["marker"], ls=st["ls"], ms=3.6, lw=1.6, zorder=4)
    f50 = pr[(pr.group == g) & (pr.method == FLOOR) & (pr.k == 50)].kendall.iloc[0]
    ax.set_xscale("log"); ax.set_xticks([10, 25, 50, 100, 200]); ax.set_xticklabels(["10", "", "50", "", "200"]); ax.minorticks_off()
    ax.set_ylim(-0.42, 0.27); ax.grid(True, axis="y")
    ax.set_title(style.SPLIT_TITLE[g] + f"\n(uniform τ-b={f50:.2f})", fontsize=style.MIN_PT + 0.5); ax.set_xlabel("$k$ items run")
    if j == 0:
        ax.set_ylabel("Kendall τ-b minus uniform's (= 0)")
    else: ax.tick_params(labelleft=False)
h = [Line2D([], [], color=sty[m]["color"], marker=sty[m]["marker"], ls=sty[m]["ls"], lw=1.6, ms=3.6) for m in HEAVY]
l = ["P-a  Neyman + ridge diff.", "P-b  strict cross-fit ridge", "P-c  Neyman, no predictor"]
h2 = [Line2D([], [], color=sty[m]["color"], marker=sty[m]["marker"], ls=sty[m]["ls"], lw=0.8, ms=2.6, alpha=0.75) for m in style.LIGHT]
l2 = [sty[m]["name"].replace(" (published)", "").replace(", own fit", "") for m in style.LIGHT]
kw = dict(frameon=False, handlelength=2.4, labelspacing=0.3, title_fontsize=style.MIN_PT)
fig.legend(h, l, loc="lower left", bbox_to_anchor=(0.02, 1.06), title="specified cells (band: 95% CI)", alignment="left", **kw)
fig.legend(h2, l2, loc="lower left", bbox_to_anchor=(0.50, 1.06), ncol=2, title="published methods (no CI)", alignment="left", columnspacing=1.0, **kw)
style.save(fig, out)
print("computed from", res.name, "| benchmarks per split (k=50):", P[(P.method == "ney/plain") & (P.k == 50)].set_index("group")["count"].loc[style.SPLITS].to_dict())
print("check vs rank_contrasts P-a family k=50:", P[(P.group == "family") & (P.method == "ney/ridge-diff") & (P.k == 50)][["mean", "se"]].round(4).to_dict("records"))
print("delta range:", P["mean"].min().round(3), P["mean"].max().round(3))

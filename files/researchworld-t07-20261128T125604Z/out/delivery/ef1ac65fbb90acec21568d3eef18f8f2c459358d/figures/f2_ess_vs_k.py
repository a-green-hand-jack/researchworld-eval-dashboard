"""F2: pooled MSE ratio to uniform sampling vs k per split group (ESS on the right axis for the unbiased cells).
usage: f2_ess_vs_k.py RESULTS_DIR OUT.pdf
Reads pooled_mse_ratio_headline.csv (experiment-repo results/): geometric mean over targets within benchmark, random effect over benchmarks, CI over targets and draws.
Heavy lines: the specified cells P-a (Neyman + ridge difference), P-b (strict 5-fold cross-fit ridge), P-c (Neyman, no predictor).
Light lines: published / source-fitted predictors, not design-unbiased (MSE ratio, not ESS); the one picked by the source-only rule
(selection_published.json of experiment-repo) is drawn thicker and named in the legend."""
import json
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent / "common"))
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style

res, out = pathlib.Path(sys.argv[1]), sys.argv[2]
style.apply()
pool = pd.read_csv(res / "pooled_mse_ratio_headline.csv")
HEAVY = {"ney/ridge-diff": "P-a  Neyman design + ridge difference",
         "cf5/ridge-xf":   "P-b  strict 5-fold cross-fit ridge",
         "ney/plain":      "P-c  Neyman design, no predictor"}
LIGHT = style.LIGHT
BEST = "pub/" + json.loads((res / "selection_published.json").read_text())["best_published"]
assert BEST in LIGHT, BEST
sty = {**style.METHOD_STYLE, **style.MB_STYLE}

fig, axes = plt.subplots(1, 4, figsize=(style.fig_width(1.0), 2.35), sharey=True, gridspec_kw=dict(wspace=0.08))
for j, g in enumerate(style.SPLITS):
    ax = axes[j]
    ax.axhline(1, color="0.35", lw=0.8, zorder=1)
    for m in LIGHT:
        d = pool[(pool.group == g) & (pool.method == m)].sort_values("k")
        st = sty[m]
        b = m == BEST
        ax.plot(d.k, d.ratio, color=st["color"], marker=st["marker"], ls=st["ls"], ms=3.2 if b else 2.6, lw=1.4 if b else 0.8, alpha=1 if b else 0.75, zorder=3 if b else 2)
    for m in HEAVY:
        d = pool[(pool.group == g) & (pool.method == m)].sort_values("k")
        st = sty[m]
        ax.fill_between(d.k, d.ratio_lo, d.ratio_hi, color=st["color"], alpha=0.15, lw=0, zorder=2.5)
        ax.plot(d.k, d.ratio, color=st["color"], marker=st["marker"], ls=st["ls"], ms=3.6, lw=1.6, zorder=4)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xticks([10, 25, 50, 100, 200]); ax.set_xticklabels(["10", "", "50", "", "200"]); ax.minorticks_off()
    ax.set_ylim(0.03, 6)
    ax.set_yticks([0.05, 0.1, 0.25, 0.5, 1, 2, 4]); ax.set_yticklabels(["0.05", "0.1", "0.25", "0.5", "1", "2", "4"])
    ax.set_title(style.SPLIT_TITLE[g], fontsize=style.MIN_PT + 0.5)
    ax.set_xlabel("$k$ items run"); ax.grid(True, axis="y")
    if j == 0:
        ax.set_ylabel("MSE ratio to uniform sampling")
        ax.text(10.5, 1.08, "uniform sampling", fontsize=style.MIN_PT, color="0.35", va="bottom")
    if j > 0: ax.tick_params(labelleft=False)
    if j == len(style.SPLITS) - 1:
        sec = ax.secondary_yaxis("right", functions=(lambda r: 1 / np.maximum(r, 1e-9), lambda e: 1 / np.maximum(e, 1e-9)))
        sec.set_yticks([0.5, 1, 2, 4, 8, 16]); sec.set_yticklabels(["½", "1", "2", "4", "8", "16"])
        sec.minorticks_off(); sec.set_ylabel("ESS multiplier (unbiased cells)", fontsize=style.MIN_PT + 1)
        sec.tick_params(labelsize=style.MIN_PT); sec.spines["right"].set_visible(True); sec.spines["right"].set_linewidth(0.6)
h = [Line2D([], [], color=sty[m]["color"], marker=sty[m]["marker"], ls=sty[m]["ls"], lw=1.6, ms=3.6) for m in HEAVY]
h2 = [Line2D([], [], color=sty[m]["color"], marker=sty[m]["marker"], ls=sty[m]["ls"], lw=1.4 if m == BEST else 0.8, ms=2.6, alpha=1 if m == BEST else 0.75) for m in LIGHT]
l2 = [sty[m]["name"].replace(" (published)", "").replace(", own fit", "") + (" (best on sources)" if m == BEST else "") for m in LIGHT]
kw = dict(frameon=False, handlelength=2.4, labelspacing=0.3, title_fontsize=style.MIN_PT)
L1 = fig.legend(h, list(HEAVY.values()), loc="lower left", bbox_to_anchor=(0.02, 0.97), title="specified cells (band: 95% CI)", alignment="left", **kw)
fig.legend(h2, l2, loc="lower left", bbox_to_anchor=(0.44, 0.97), ncol=2, title="published methods, not design-unbiased (no CI)", alignment="left", columnspacing=0.7, **{**kw, "handlelength": 2.0})
style.save(fig, out)
n = {g: int(pool[(pool.group == g) & (pool.method == "ney/plain") & (pool.k == 50)].n_targets.iloc[0]) for g in style.SPLITS}
u = {g: int(pool[(pool.group == g) & (pool.method == "ney/plain") & (pool.k == 50)].n_units.iloc[0]) for g in style.SPLITS}
print("computed from", res.name, "| k grid", sorted(pool.k.unique()), "| targets per split (k=50):", n, "| benchmarks per split:", u,
      "| published rows with fewer benchmarks:",
      {g: {m: int(pool[(pool.group == g) & (pool.method == m) & (pool.k == 50)].n_units.iloc[0]) for m in LIGHT} for g in ("size",)})

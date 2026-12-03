"""Fig. 6 (appendix, C5): ceiling vs achieved, bias split, interval coverage. Neyman design (the only fixed-size stratified design with a variance estimator).

Input: results/ceiling.csv (14_ceiling.py, one row per benchmark x regime x n x selection). Display only: each marker is the
median over benchmarks, the bar the min-max over benchmarks (no inference). The ceiling rows (oracle_*) use the target's labels and
bound only their f-hat class.
(a, b) RMSE ratio to the random mean at n = 50 / 200; (c) per-model (seed-level) RMS bias and regime-level |mean bias|, both divided by the
RMSE of the random mean; (d) 95% CI coverage over subset draws, n = 50 (filled) and 200 (open), nominal 0.95.
usage: python3 figures/fig_ceiling.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import style, load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
df = load.read("ceiling.csv", rdir)
df = df[df.selection == "neyman"]
style.apply()
regimes = [r for r in ("iid", "frontier", "family") if r in set(df.regime)]
GREY = style.ORACLE_COLOR
# (column prefix, colour, marker, label); ceilings are grey and hollow-ish, never a method colour
SERIES = [
    ("diff_src", style.METHOD["diff_src"]["color"], "o", "diff-src (source $\\hat f$)"),
    ("diff_lr", style.METHOD["diff_lr"]["color"], "^", "same-sample low-rank $\\hat f$"),
    ("oracle_lr", GREY, "s", "ceiling: target-fitted low-rank $\\hat f$"),
    ("oracle_nn", "#444444", "D", "ceiling: target-fitted nearest-neighbour $\\hat f$"),
]
COVER = [s for s in SERIES if s[0] in ("diff_src", "diff_lr")]
BIAS = [s for s in SERIES if s[0] in ("diff_src", "diff_lr")]


def stat(g, col):
    v = g[col].dropna().values
    return (np.median(v), v.min(), v.max()) if len(v) else (np.nan,) * 3


def panel(ax, series, n, colfn, dodge_w=0.17, filled=True, offset=0.0):
    m = len(series)
    for i, (p, c, mk, _) in enumerate(series):
        xs, ys, lo, hi = [], [], [], []
        for k, r in enumerate(regimes):
            g = df[(df.regime == r) & (df.n == n)]
            y, a, b = stat(g, colfn(p))
            xs.append(k + (i - (m - 1) / 2) * dodge_w + offset); ys.append(y); lo.append(y - a); hi.append(b - y)
        ax.errorbar(xs, ys, yerr=[lo, hi], fmt="none", ecolor=c, elinewidth=0.8, capsize=0, zorder=2)
        ax.scatter(xs, ys, s=22, marker=mk, color=c if filled else "white", edgecolor=c, linewidths=0.9, zorder=3)
    ax.set_xticks(range(len(regimes))); ax.set_xticklabels([style.REGIME_TITLE[r].split()[0] for r in regimes])
    ax.set_xlim(-0.6, len(regimes) - 0.4)


fig, axs = plt.subplots(2, 2, figsize=(style.TEXT_WIDTH_IN, 4.1))
for ax, n, lab in ((axs[0, 0], 50, "(a)"), (axs[0, 1], 200, "(b)")):
    ax.axhline(1.0, color=style.REF_COLOR, lw=0.9, zorder=1)
    panel(ax, SERIES, n, lambda p: f"{p}_rmse_ratio")
    ax.set_title(f"{lab} RMSE ratio, $n={n}$", pad=3, loc="left")
axs[0, 0].set_ylabel("ratio to random mean")
lim = (min(axs[0, 0].get_ylim()[0], axs[0, 1].get_ylim()[0]), max(axs[0, 0].get_ylim()[1], axs[0, 1].get_ylim()[1]))
for a in axs[0]: a.set_ylim(lim)
# (c) bias split, n = 50: filled = RMS over models of the fixed-model bias; open = |regime-level mean bias|
ax = axs[1, 0]
cc = df[df.n == 50].copy()
for p, c, mk, _ in BIAS:
    cc[f"{p}_rb"] = cc[f"{p}_regime_bias"].abs() / cc["rmse_random_srs"]
    cc[f"{p}_sb"] = cc[f"{p}_rms_seed_bias"] / cc["rmse_random_srs"]
m = len(BIAS)
for i, (p, c, mk, _) in enumerate(BIAS):
    for filled, col in ((True, f"{p}_sb"), (False, f"{p}_rb")):
        xs, ys, lo, hi = [], [], [], []
        for k, r in enumerate(regimes):
            y, a, b = stat(cc[cc.regime == r], col)
            xs.append(k + (i - (m - 1) / 2) * 0.3 + (0.07 if not filled else -0.07)); ys.append(y); lo.append(y - a); hi.append(b - y)
        ax.errorbar(xs, ys, yerr=[lo, hi], fmt="none", ecolor=c, elinewidth=0.8, zorder=2)
        ax.scatter(xs, ys, s=22, marker=mk, color=c if filled else "white", edgecolor=c, linewidths=0.9, zorder=3)
ax.set_xticks(range(len(regimes))); ax.set_xticklabels([style.REGIME_TITLE[r].split()[0] for r in regimes]); ax.set_xlim(-0.6, len(regimes) - 0.4)
ax.set_ylim(bottom=0); ax.set_title("(c) bias / RMSE of random mean, $n=50$", pad=3, loc="left")
ax.set_ylabel("relative bias")
# (d) coverage
ax = axs[1, 1]
ax.axhline(0.95, color=style.REF_COLOR, lw=0.9, ls=(0, (4, 2)), zorder=1)
panel(ax, COVER, 50, lambda p: f"{p}_coverage95", dodge_w=0.3, filled=True, offset=-0.07)
panel(ax, COVER, 200, lambda p: f"{p}_coverage95", dodge_w=0.3, filled=False, offset=0.07)
ax.set_title("(d) 95% CI coverage", pad=3, loc="left"); ax.set_ylabel("coverage")
lo_c = df[df.n.isin([50, 200])][[f"{p}_coverage95" for p, *_ in COVER]].min().min()
ax.set_ylim(min(0.8, lo_c - 0.02), 1.0)
h = [Line2D([], [], color=c, marker=mk, ls="", ms=5, label=l) for _, c, mk, l in SERIES]
h += [Line2D([], [], color="k", marker="o", mfc="k", ls="", ms=5, label="(c) RMS per-model bias; (d) $n=50$"),
      Line2D([], [], color="k", marker="o", mfc="w", ls="", ms=5, label="(c) |regime-level bias|; (d) $n=200$")]
h += [Line2D([], [], color=style.REF_COLOR, lw=0.9, ls=(0, (4, 2)), label="0.95 nominal")]
style.legend_below(fig, h, 2, 1.2, 0.5)
fig.subplots_adjust(left=0.1, right=0.995, top=0.95, bottom=0.08, wspace=0.28, hspace=0.45)
style.save(fig, os.path.join(out, "fig_ceiling.pdf"))
print("wrote fig_ceiling.pdf")

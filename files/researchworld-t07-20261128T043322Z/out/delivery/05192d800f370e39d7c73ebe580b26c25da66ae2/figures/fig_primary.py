"""Fig. 2 (C1a/C1b, C5 ceiling line): RMSE ratio to the random subset mean vs n, one panel per regime.

Input: results/primary.csv (11_primary.py: random-effects pooled ratio over benchmarks, 95% CI from the
family-clustered bootstrap, Holm-adjusted non-inferiority flag at the primary budgets).
Second row: interval coverage (results/coverage_table.csv) of neyman|diff_src, neyman|diff_lr, strat|ht.
Draws: members of the neyman|{diff_src, dsplit_lr, diff_lr} family (the named primary, is_named_primary == 1, with a heavier line); target-informed oracle rows
(`oracle_*`) as a grey dashed unattainable reference; margin 1.05 (C1a) and 1.0 (C1b).
usage: python3 figures/fig_primary.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import style, load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
df = load.read("primary.csv", rdir)
style.apply()
MARGIN = 1.05
PRIMARY_N = (50, 200)
regimes = [r for r in ("iid", "frontier", "family") if r in set(df.regime)]
cov = load.read("coverage_table.csv", rdir)
fig, grid = plt.subplots(2, len(regimes), figsize=(style.TEXT_WIDTH_IN, 3.0), sharey="row",
                         gridspec_kw=dict(height_ratios=[2.0, 0.95]))
axes = np.atleast_2d(grid)[0]
caxes = np.atleast_2d(grid)[1]
ests = [e for e in style.EST_STYLE if e in set(df.estimator)]


def is_primary(g):
    return "is_named_primary" in g and bool((g.is_named_primary == 1).any())


dodge = {e: 10 ** ((i - (len(ests) - 1) / 2) * 0.035) for i, e in enumerate(ests)}
for ax, regime in zip(axes, regimes):
    g0 = df[(df.regime == regime) & (df.selection == "neyman")]
    for n in PRIMARY_N:
        ax.axvspan(n * 0.82, n * 1.22, color="#f1f1f1", lw=0, zorder=0)
    ax.axhline(1.0, color=style.REF_COLOR, lw=0.9, zorder=1)
    ax.axhline(MARGIN, color=style.REF_COLOR, lw=0.9, ls=(0, (4, 2)), zorder=1)
    for e in ests:
        g = g0[g0.estimator == e].sort_values("n")
        st = style.EST_STYLE[e]
        x = g.n.values * dodge[e]
        lw = 1.9 if is_primary(g) else 0.8   # named primary estimator (PRESPEC.md): heavier line, marked in the legend
        ax.plot(x, g.pooled_ratio, color=st["color"], lw=lw, zorder=2)
        ax.errorbar(x, g.pooled_ratio, yerr=[g.pooled_ratio - g.lo, g.hi - g.pooled_ratio], fmt="none",
                    ecolor=st["color"], elinewidth=0.9, capsize=1.5, zorder=2)
        prim = g.n.isin(PRIMARY_N).values
        # filled = Holm-adjusted non-inferiority (CI upper <= 1.05) passed at a primary budget; open = not passed
        ok = g.noninferior_H1.fillna(False).astype(bool).values if "noninferior_H1" in g else np.zeros(len(g), bool)
        ax.scatter(x[~prim], g.pooled_ratio.values[~prim], s=14, marker=st["marker"], color=st["color"], zorder=3)
        ax.scatter(x[prim & ok], g.pooled_ratio.values[prim & ok], s=30, marker=st["marker"], color=st["color"], zorder=4)
        ax.scatter(x[prim & ~ok], g.pooled_ratio.values[prim & ~ok], s=30, marker=st["marker"], facecolor="white",
                   edgecolor=st["color"], linewidths=1.0, zorder=4)
    orc = [e for e in set(g0.estimator) if e.startswith("oracle")]
    for k, e in enumerate(sorted(orc)):  # oracle_lr dashed, oracle_nn dash-dot
        g = g0[g0.estimator == e].sort_values("n")
        ax.plot(g.n, g.pooled_ratio, color=style.ORACLE_COLOR, ls=(0, (2, 2)) if k == 0 else (0, (5, 2, 1, 2)), lw=1.1, zorder=2)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xticks([10, 50, 200, 500]); ax.set_xticklabels(["10", "50", "200", "500"])
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_title(style.REGIME_TITLE[regime], pad=3)
    ax.set_xlabel("items evaluated $n$", labelpad=1)
axes[0].set_ylabel("RMSE ratio to random mean")

# second row: coverage of the nominal 95% interval at the two primary budgets (Neyman design for the model-based estimators,
# stratified design for the plain stratified mean); filled = mean over benchmarks, open = worst benchmark
COV = [("neyman|diff_src", "diff_src"), ("neyman|diff_lr", "diff_lr"), ("strat|ht", "strat_ht")]
for ax, regime in zip(caxes, regimes):
    ax.axhline(0.95, color=style.REF_COLOR, lw=0.9, ls=(0, (4, 2)), zorder=1)
    for gi, n in enumerate(PRIMARY_N):
        for j, (m, key) in enumerate(COV):
            g = cov[(cov.regime == regime) & (cov.n == n) & (cov.method == m)]
            if g.empty:
                continue
            g = g.iloc[0]
            st = style.METHOD[key]
            x = gi + (j - 1) * 0.22
            ax.plot([x, x], [g.coverage_worst, g.coverage_mean], color=st["color"], lw=0.9, zorder=2)
            ax.scatter([x], [g.coverage_mean], s=22, marker=st["marker"], color=st["color"], zorder=4)
            ax.scatter([x], [g.coverage_worst], s=22, marker=st["marker"], facecolor="white", edgecolor=st["color"], linewidths=1.0, zorder=4)
    ax.set_xlim(-0.5, len(PRIMARY_N) - 0.5)
    ax.set_xticks(range(len(PRIMARY_N))); ax.set_xticklabels([f"$n$ = {n}" for n in PRIMARY_N])
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.grid(axis="x", visible=False)
caxes[0].set_ylim(0.65, 1.0)
caxes[0].set_yticks([0.7, 0.8, 0.9, 1.0]); caxes[0].set_yticklabels(["0.7", "0.8", "0.9", "1.0"])
caxes[0].set_ylabel("interval coverage")
shown = df[(df.selection == "neyman") & (df.estimator.isin(list(style.EST_STYLE)) | df.estimator.str.startswith("oracle"))]
lo_all = float(min(shown.lo.min(), shown.pooled_ratio.min())); hi_all = float(max(shown.hi.max(), MARGIN))
axes[0].set_ylim(lo_all / 1.08, hi_all * 1.08)
cand = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.4, 2.0, 3.0]   # log-spaced; 1.0 is always drawn
tk = [t for t in cand if lo_all / 1.08 <= t <= hi_all * 1.08]
for ax in axes:
    ax.set_yticks(tk); ax.set_yticklabels([f"{t:g}" for t in tk])
# direct labels on the first panel's lines only for reference lines; legend below all panels
from matplotlib.lines import Line2D
h = [Line2D([], [], color=style.EST_STYLE[e]["color"], marker=style.EST_STYLE[e]["marker"], ms=4.5,
            lw=1.9 if is_primary(df[(df.selection == "neyman") & (df.estimator == e)]) else 0.8,
            label=style.EST_STYLE[e]["label"] + (" (named primary)" if is_primary(df[(df.selection == "neyman") & (df.estimator == e)]) else ""))
     for e in ests]
# two columns of six, grouped: estimators and ceilings | reference lines and the two marker conventions
h.append(Line2D([], [], color=style.METHOD["strat_ht"]["color"], marker="h", ms=4.5, lw=0, label="stratified mean (coverage only)"))
if any(e.startswith("oracle") for e in set(df.estimator)):
    h.append(Line2D([], [], color=style.ORACLE_COLOR, ls=(0, (2, 2)), lw=1.1, label="target-fitted low-rank (unattainable)"))
    h.append(Line2D([], [], color=style.ORACLE_COLOR, ls=(0, (5, 2, 1, 2)), lw=1.1, label="target-fitted kNN (unattainable)"))
h.append(Line2D([], [], color=style.REF_COLOR, lw=0.9, label="1.0: random mean"))
h.append(Line2D([], [], color=style.REF_COLOR, lw=0.9, ls=(0, (4, 2)), label="dashed: 1.05 margin; 0.95 nominal"))
h.append(Line2D([], [], color="k", marker="o", mfc="k", ls="", ms=5, label="filled: passes non-inferiority; mean coverage"))
h.append(Line2D([], [], color="k", marker="o", mfc="w", ls="", ms=5, label="open: fails it; worst-benchmark coverage"))
style.legend_below(fig, h, 2, 1.2, 0.5)
fig.subplots_adjust(left=0.085, right=0.995, top=0.94, bottom=0.115, wspace=0.08, hspace=0.55)
style.save(fig, os.path.join(out, "fig_primary.pdf"))

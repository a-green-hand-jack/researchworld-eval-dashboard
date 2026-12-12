"""Fig. 4 (C3): gain over the random subset mean against budget n, frontier depth k and shift distance.

Inputs: results/cell_summary.csv (panels a, b: per-benchmark RMSE ratio, shown as the median over benchmarks with the
min-max range; no inference) and results/per_model.parquet (panel c: per-model RMSE over draws of a method divided by that of
srs|mean for the same target, split and n; binned medians with interquartile range, equal-count bins pooled over benchmarks
in the frontier regime). Panels show estimators diff-src [neyman], low-rank prediction only [srs] and ridge [srs].
usage: python3 figures/fig_doseresponse.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import style, load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
cs = load.read("cell_summary.csv", rdir)
pm = pd.read_parquet(os.path.join(rdir, "per_model.parquet"))
style.apply()
BUNDLES = [("neyman", "diff_src"), ("srs", "pred_lr"), ("srs", "ridge")]
N_C = 50      # budget of panel (b) and (c)
K_ORDER = ["top0.05", "top0.10", "top0.20"]
K_LABEL = ["5%", "10%", "20%"]
fig, (a, b, c) = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH_IN, 2.25), sharey=True)


def band(ax, x, g, st):
    """median over benchmarks of the ratio with min-max range."""
    q = g.groupby(x).rmse_ratio.agg(["median", "min", "max", "count"]).reset_index()
    q = q[q["count"] >= 2]   # budgets above N/4 are not run on small benchmarks: the set of benchmarks behind a point varies with n (caption says so)
    ax.fill_between(q[x], q["min"], q["max"], color=st["color"], alpha=0.15, lw=0, zorder=1)
    ax.plot(q[x], q["median"], color=st["color"], marker=st["marker"], ms=4, lw=1.2, zorder=3)


for sel, est in BUNDLES:
    st = style.METHOD[est]
    g = cs[(cs.regime == "frontier") & (cs.regime_param == "ALL") & (cs.selection == sel) & (cs.estimator == est)]
    band(a, "n", g, st)
    g = cs[(cs.regime == "frontier") & (cs.regime_param.isin(K_ORDER)) & (cs.n == N_C) & (cs.selection == sel) & (cs.estimator == est)].copy()
    g["k"] = g.regime_param.map({k: i for i, k in enumerate(K_ORDER)})
    band(b, "k", g, st)
base = pm[pm.method == "srs|mean"].set_index(["bench", "regime", "split_id", "model", "n"]).rmse_over_draws
pm50 = pm[(pm.n == N_C) & (pm.regime == "frontier")]   # the shift dial exists in the frontier regime; pooling regimes would hide the frontier loss
cuts = np.quantile(pm50.shift_dist, np.linspace(0, 1, 6))
for sel, est in BUNDLES:
    st = style.METHOD[est]
    g = pm50[pm50.method == f"{sel}|{est}"].copy()
    g["ratio"] = g.rmse_over_draws.values / base.reindex(pd.MultiIndex.from_frame(g[["bench", "regime", "split_id", "model", "n"]])).values
    g["bin"] = np.clip(np.searchsorted(cuts, g.shift_dist, side="right") - 1, 0, 4)
    q = g.groupby("bin").agg(x=("shift_dist", "median"), med=("ratio", "median"),
                             lo=("ratio", lambda v: v.quantile(0.25)), hi=("ratio", lambda v: v.quantile(0.75)))
    c.fill_between(q.x, q.lo, q.hi, color=st["color"], alpha=0.15, lw=0, zorder=1)
    c.plot(q.x, q.med, color=st["color"], marker=st["marker"], ms=4, lw=1.2, zorder=3)
for ax in (a, b, c):
    ax.axhline(1.0, color=style.REF_COLOR, lw=0.9, zorder=2)
    ax.set_yscale("log")
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
a.set_xscale("log"); a.set_xticks([10, 50, 200]); a.set_xticklabels(["10", "50", "200"])
a.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
a.set_xlabel("items evaluated $n$")
b.set_xlim(-0.3, 2.3); b.set_xticks(range(3)); b.set_xticklabels(K_LABEL); b.set_xlabel("targets: top $k$ models")
c.set_xlabel("distance to nearest source"); c.set_xticks([0.1, 0.2, 0.3]); c.set_xlim(0.08, 0.31)
a.set_title("(a) vs $n$, frontier", pad=3); b.set_title(f"(b) vs $k$, $n={N_C}$", pad=3); c.set_title(f"(c) per model, frontier", pad=3)
a.set_ylabel("RMSE ratio to random mean")
lo, hi = a.get_ylim()
tk = [t for t in (0.3, 0.5, 0.7, 1.0, 1.5, 2.0, 3.0) if lo <= t <= hi]
a.set_yticks(tk); a.set_yticklabels([f"{t:g}" for t in tk])
h = [Line2D([], [], color=style.METHOD[e]["color"], marker=style.METHOD[e]["marker"], ms=4, lw=1.2,
            label=f"{style.METHOD[e]['label']} [{s}]") for s, e in BUNDLES]
style.legend_below(fig, h, 3, 1.0, 0.4)
fig.subplots_adjust(left=0.085, right=0.995, top=0.9, bottom=0.2, wspace=0.08)
style.save(fig, os.path.join(out, "fig_doseresponse.pdf"))

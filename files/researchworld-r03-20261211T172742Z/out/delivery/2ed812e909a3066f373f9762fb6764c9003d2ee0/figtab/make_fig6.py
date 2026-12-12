"""Fig. 6: margin curve m(k) of S6+P5 minus random-k (S0+P5): the smallest margin m at which the 90% group-bootstrap CI of the paired difference lies inside [-m, m].
(a) MTEB, (b) Open LLM. 'Random matches' holds at every margin above the curve at that k, and at none below it.

usage: python3 -m figtab.make_fig6 RESULTS_DIR OUT.pdf     (repo root as cwd)
Reads RESULTS_DIR/margin_curve/margin_curve.csv (headline fixed-k_max subset). Horizontal lines: delta_floor of the group hold-out row (0.25 of the mean per-benchmark floor RMSE)
and, on MTEB, the pre-set gap-based delta (0 on Open LLM, not drawn). A restatement of the contrast CIs, not a new test.
"""
import sys, pathlib
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
from figtab import style, provenance, check_pdf

res = pathlib.Path(sys.argv[1]); out = sys.argv[2]
style.apply(); C = style.COLORS
src = res / "margin_curve/margin_curve.csv"
d = pd.read_csv(src); d = d[d.subset == "fixed"]
fig, ax = plt.subplots(1, 2, figsize=style.fig_size("text", 0.40), sharey=True)
PANELS = [(ax[0], "MTEB", [("G", "held-out organisations (G)", C["designed"], "-", "o"), ("S", "strongest quarter (S)", C["other2"], "--", "s"), ("T", "newest (T)", C["other"], ":", "^")], "(a) MTEB"),
          (ax[1], "OLB", [("G", "held-out families (G)", C["designed"], "-", "o"), ("S", "strongest quarter (S)", C["other2"], "--", "s")], "(b) Open LLM")]
meta = {}
for a, mat, curves, title in PANELS:
    g0 = d[(d.matrix == mat) & (d.split == "G")]
    a.axhline(g0.delta_floor.iloc[0], color="k", lw=0.8, ls="--"); a.text(1.0, g0.delta_floor.iloc[0] * 1.06, "\u03b4_floor", ha="left", va="bottom")
    if g0.delta.iloc[0] > 0:
        a.axhline(g0.delta.iloc[0], color="k", lw=0.8, ls=":"); a.text(30, g0.delta.iloc[0] * 1.06, "pre-set \u03b4", ha="center", va="bottom")
    for sp, lab, col, ls, mk in curves:
        g = d[(d.matrix == mat) & (d.split == sp)].sort_values("k")
        a.plot(g.k, g.m_pts, color=col, ls=ls, marker=mk, label=lab)
        meta[f"{title}|{sp}"] = dict(n_models=int(g.n_models.iloc[0]), n_groups=int(g.n_groups.iloc[0]), delta_floor=float(g.delta_floor.iloc[0]), delta=float(g.delta.iloc[0]))
    if mat == "OLB":
        g = d[(d.matrix == "OLB_uploader") & (d.split == "G")].sort_values("k")
        a.plot(g.k, g.m_pts, color=C["theory"], ls="-.", marker="v", ms=2.5, label="uploaders held out (G)")
        meta[f"{title}|uploader G"] = dict(n_models=int(g.n_models.iloc[0]), n_groups=int(g.n_groups.iloc[0]), delta_floor=float(g.delta_floor.iloc[0]))
    a.set_xscale("log"); a.set_yscale("log")
    ks = sorted(d[d.matrix == mat].k.unique()); a.xaxis.set_major_locator(FixedLocator([k for k in ks if k in (1, 2, 3, 5, 8, 13, 20, 50, 109)]))
    a.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}")); a.xaxis.set_minor_locator(NullLocator())
    a.set_xlabel(f"$k$\n{title}")
    h, l = a.get_legend_handles_labels(); a.legend(h, l, loc="lower left", frameon=False, handlelength=2.0, labelspacing=0.25)
ax[0].set_ylabel("margin $m(k)$ (points)")
ax[0].yaxis.set_major_locator(FixedLocator([0.1, 0.3, 1, 3])); ax[0].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}")); ax[0].yaxis.set_minor_locator(NullLocator())
ax[0].set_ylim(0.05, 8)
fig.savefig(out)
provenance.write(out, [src], {"panels": meta, "data scope": "S6+P5 vs S0+P5 on the common target set; fixed k_max subset; 90% group-bootstrap CI of the paired difference; G/S/T = held-out groups / strongest quarter / newest; delta_floor of the G row",
                              "script": "figtab/make_fig6.py"}, root=res)
print(check_pdf.check(out))

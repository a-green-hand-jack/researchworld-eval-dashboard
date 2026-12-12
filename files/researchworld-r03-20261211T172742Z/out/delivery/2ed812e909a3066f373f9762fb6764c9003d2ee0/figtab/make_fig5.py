"""Fig. 5: the excess over the floor of S6+P5, measured against the T1 prediction (PREREG Addendum 2 claim (iii)).
(a) Open LLM, held-out families (G); (b) Open LLM, strongest quarter (S); (c) MTEB, held-out organisations (G).

usage: python3 -m figtab.make_fig5 RESULTS_DIR OUT.pdf     (repo root as cwd)
Reads RESULTS_DIR/excess_pred_vs_meas/{olb,mteb}.csv. G: measured and predicted are means over the 10 outer folds with the 90% t-interval over folds
(`*_fold_*`); S: one outer fold, so the 90% group-bootstrap interval. The T1 excess uses no measured score, hence its narrow interval.
Only points above zero can be drawn on the log axis; none of the plotted measured values is negative (checked below).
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
olb = pd.read_csv(res / "excess_pred_vs_meas/olb.csv"); mt = pd.read_csv(res / "excess_pred_vs_meas/mteb.csv")
fig, ax = plt.subplots(1, 3, figsize=style.fig_size("text", 0.40), sharey=True)
PANELS = [(ax[0], olb, "G", "(a) Open LLM, held-out families", True), (ax[1], olb, "S", "(b) Open LLM, strongest quarter", False),
          (ax[2], mt, "G", "(c) MTEB, held-out organisations", True)]
used = {}
for a, df, sp, title, fold in PANELS:
    d = df[df.split == sp].sort_values("k")
    sfx = "_fold" if fold else ""
    m, ml, mh = (d[c] for c in (f"meas{sfx}_mean" if fold else "meas", f"meas{sfx}_lo90", f"meas{sfx}_hi90"))
    if fold: m = d["meas_fold_mean"]
    p, pl, ph = (d["pred_fold_mean"], d["pred_fold_lo90"], d["pred_fold_hi90"]) if fold else (d["pred"], d["pred_lo90"], d["pred_hi90"])
    assert (ml > 0).all() and (pl > 0).all(), "log axis needs positive intervals"
    a.fill_between(d.k, ml, mh, color=C["designed"], alpha=0.22, lw=0)
    a.plot(d.k, m, color=C["designed"], marker="o", label="measured, S6+P5")
    a.fill_between(d.k, pl, ph, color=C["theory"], alpha=0.25, lw=0)
    a.plot(d.k, p, color=C["theory"], ls="-.", marker="v", ms=3, label="T1 prediction")
    a.set_xscale("log"); a.set_yscale("log")
    ks = sorted(d.k.unique()); a.xaxis.set_major_locator(FixedLocator([k for k in ks if k in (1, 2, 3, 5, 8, 13, 20, 50, 109)]))
    a.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}")); a.xaxis.set_minor_locator(NullLocator())
    a.set_xlabel(f"$k$\n{title}")
    used[title] = dict(split=sp, n_models=int(d.n_models.iloc[0]), n_groups=int(d.n_groups.iloc[0]), n_folds=int(d.n_folds.iloc[0]), interval="90% t over 10 folds" if fold else "90% group bootstrap, one fold")
ax[0].set_ylabel("excess over the floor (points)")
ax[0].yaxis.set_major_locator(FixedLocator([0.1, 0.3, 1, 3, 6])); ax[0].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}")); ax[0].yaxis.set_minor_locator(NullLocator())
h, l = ax[0].get_legend_handles_labels()
fig.legend(h, l, loc="outside lower center", ncol=2, handlelength=2.0, columnspacing=1.5)
fig.savefig(out)
provenance.write(out, [res / "excess_pred_vs_meas/olb.csv", res / "excess_pred_vs_meas/mteb.csv"],
                 {"panels": used, "data scope": "common target set; S6+P5; fixed k_max subset of each split; floor = each model's all-others floor", "script": "figtab/make_fig5.py"}, root=res)
print(check_pdf.check(out))

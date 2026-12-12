"""F4: time to fit and time to generalize vs width, and their ratio (the delay), at fixed n; one row per arm.

Kaplan-Meier medians (censoring at the step each run ended) with their bootstrap CI from each arm's delay.csv; a point is
hollow when more than half of its runs are censored (the median is then a lower bound), and omitted when the KM median
does not exist.
columns  t_train99 (time to fit) | t_val95 (time to generalize) | ratio t_val95/t_train99 (dotted line: pre-registered theta)
         the ratio excludes runs whose t_train99 is at the evaluation resolution (delay_ratio95 of delay.csv)
rows     one per --row LABEL=DELAY_CSV (e.g. standard, width-stable); the same n and axes in every row
usage: python -I figtab/f4_delay_width.py OUT_PDF --n N1,N2,N3 --row LABEL=DELAY_CSV [--row ...] [--theta 10] [--tau]
       --tau: first two columns in units of 1/(lr*wd)
"""
import argparse, json, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, str(Path(__file__).parent))
import style

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--n", required=True); ap.add_argument("--row", action="append", required=True)
ap.add_argument("--theta", type=float, default=10); ap.add_argument("--tau", action="store_true")
a = ap.parse_args()
ns = [int(x) for x in a.n.split(",")]
rows = [r.split("=", 1) for r in a.row]
w = style.apply()
nr = len(rows)
fig, ax = plt.subplots(nr, 3, figsize=(w, 1.95 * nr + 0.35), squeeze=False, sharex=True, gridspec_kw=dict(wspace=0.5, hspace=0.18))
cols = ["#0072B2", "#D55E00", "#009E73", "#CC79A7"]
u = r" ($1/\mathrm{lr}\,\mathrm{wd}$)" if a.tau else " (steps)"
ylab = [r"$t_{\rm train99}$" + u, r"$t_{\rm val95}$" + u, r"$t_{\rm val95}/t_{\rm train99}$"]
log = {"rows": dict(rows), "n": ns, "tau_units": a.tau, "cells": {}}
for ri, (lab, path) in enumerate(rows):
    df = pd.read_csv(path)
    for c, n in zip(cols, ns):
        g = df[df.n_train == n].sort_values("d_model")
        for ci_, base in enumerate(["t_train99", "t_val95", "delay_ratio95"]):
            col = base + "_tau" if (a.tau and base != "delay_ratio95") else base
            mcol = f"{col}_km_median" if f"{col}_km_median" in g else f"{col}_median"  # delay.csv names the tau-unit median without _km
            h = g[g[mcol].notna()]
            lo, hi = h[f"{col}_ci_lo"].values, h[f"{col}_ci_hi"].values
            y = h[mcol].values
            A = ax[ri, ci_]
            A.errorbar(h.d_model, y, yerr=[np.clip(y - lo, 0, None), np.clip(hi - y, 0, None)], color=c, lw=0.8, marker="none", capsize=1, elinewidth=0.6)
            cen = (h.censored_fraction > 0.5).values
            for sel, mfc in ((~cen, c), (cen, "w")):
                A.plot(h.d_model[sel], y[sel], "o", mfc=mfc, mec=c, ms=3.5, ls="")
        log["cells"][f"{lab}/n={n}"] = g[["d_model", "n_runs", "censored_fraction"]].to_dict("list")
    for ci_ in range(3):
        ax[ri, ci_].set_yscale("log"); ax[ri, ci_].set_ylabel(ylab[ci_])
    ax[ri, 2].axhline(a.theta, color="0.4", ls=":", lw=0.8)
    ax[ri, 0].annotate(lab, xy=(0.04, 0.05), xycoords="axes fraction", fontsize=7, fontweight="bold")
# columns share y within a column across rows, so the arms read against one scale
for ci_ in range(3):
    lo_ = min(A.get_ylim()[0] for A in ax[:, ci_]); hi_ = max(A.get_ylim()[1] for A in ax[:, ci_])
    for A in ax[:, ci_]: A.set_ylim(lo_, hi_)
for A in ax.ravel():
    A.set_xscale("log"); A.set_xticks([8, 32, 128]); A.set_xticklabels([8, 32, 128]); A.minorticks_off()
for A in ax[-1]: A.set_xlabel("model width $d$")
h = [Line2D([], [], color=c, label=f"$n$={n}") for c, n in zip(cols, ns)]
h += [Line2D([], [], color="k", marker="o", mfc="w", ls="", ms=3, label=">half of runs censored")]
fig.legend(handles=h, loc="lower center", ncol=len(h), frameon=False, bbox_to_anchor=(0.5, -0.005), columnspacing=1, handlelength=1.4)
fig.subplots_adjust(left=0.1, right=0.99, bottom=0.25 / nr + 0.08 if nr > 1 else 0.27, top=0.98)
fig.savefig(a.out)
json.dump(log, open(Path(a.out).with_suffix(".log.json"), "w"), indent=1, default=float)

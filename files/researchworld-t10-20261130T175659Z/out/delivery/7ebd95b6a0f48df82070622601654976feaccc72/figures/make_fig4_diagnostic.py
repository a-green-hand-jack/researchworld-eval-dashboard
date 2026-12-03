"""Fig. 4 (C4): label-only n-sample diagnostic. Predicted width ratio (from the n labeled points only) vs measured paired
width ratio isotonic_xfit / PPI++ (ppi-python), one point per (dataset or scenario, n, N) cell with n >= 50.
Not the population ceiling of Table 1. Reads code/results/diagnostic.csv; writes fig4_diagnostic.pdf."""
import os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style as S

here = os.path.dirname(os.path.abspath(__file__))
res = os.path.join(here, "..", "code", "results")
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "fig4_diagnostic.pdf")
GAIN = 0.98   # 'gain' = ratio below 1 - margin (predicted: mean predicted ratio; measured: upper CI)
figsize = S.apply(S.HALF_WIDTH * 1.55, ratio=0.82)
fig, ax = plt.subplots(figsize=figsize)
d = pd.read_csv(os.path.join(res, "diagnostic.csv"))
d = d[d.n >= 50]
lo, hi = 0.5, 1.16
ax.axhspan(1 - S.EQUIV_MARGIN, 1 + S.EQUIV_MARGIN, color="#BBBBBB", alpha=0.35, lw=0, zorder=0)
ax.axvspan(1 - S.EQUIV_MARGIN, 1.0, color="#BBBBBB", alpha=0.35, lw=0, zorder=0)
ax.plot([lo, hi], [lo, hi], color="#444444", lw=0.7, zorder=1)
for exp, mk, col, ms, lab in (("E2", "o", S._OI["blue"], 3.4, "synthetic cells"), ("E3", "D", S._OI["verm"], 3.8, "real-data cells")):
    g = d[d.experiment == exp]
    ax.plot(g.predicted_ratio_mean, g.measured_ratio, mk, ms=ms, mfc=col, mec="white", mew=0.3, alpha=0.8, ls="none", zorder=3)
ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
ax.set_xlabel("predicted width ratio (labeled data only)")
ax.set_ylabel("measured width ratio vs PPI++")
ax.legend(handles=[Line2D([], [], marker=mk, ls="none", color=col, ms=4, label=lab)
                   for mk, col, lab in (("o", S._OI["blue"], "synthetic cells"), ("D", S._OI["verm"], "real-data cells"))],
          loc="upper left", handletextpad=0.2, borderaxespad=0.1)
S.check_min_font(fig)
fig.savefig(out)
for exp, g in d.groupby("experiment"):
    pg, mg = g.predicted_ratio_mean < GAIN, g.measured_ratio_hi < GAIN
    print(exp, "cells", len(g), "pred gain", int(pg.sum()), "meas gain", int(mg.sum()), "both", int((pg & mg).sum()),
          "pred not meas", int((pg & ~mg).sum()), "meas not pred", int((~pg & mg).sum()),
          "spearman", round(g.predicted_ratio_mean.corr(g.measured_ratio, method="spearman"), 3))
print("wrote", out)

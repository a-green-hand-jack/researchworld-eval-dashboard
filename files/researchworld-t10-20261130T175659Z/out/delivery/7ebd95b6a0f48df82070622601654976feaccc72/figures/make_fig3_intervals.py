"""Fig. 3 (C5): interval construction for PPI++ (ppi-python point estimate), binary Y, N/n = 1.
Top: coverage by construction; bottom: width relative to the Wald interval of the same estimator (paired draws).
Open marker = the cell's MC coverage interval excludes 0.95 (not ranked); faded marker = finite-population demonstration ((n+N)/pool > 0.05, fp_demo: width shown, coverage not claimed, never ranked). Reads code/results/construction.csv."""
import os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style as S

here = os.path.dirname(os.path.abspath(__file__))
res = os.path.join(here, "..", "code", "results")
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "fig3_intervals.pdf")
EST, RATIO = "ppipp", 1
figsize = S.apply(S.TEXT_WIDTH, ratio=0.52)
fig, ax = plt.subplots(2, 4, figsize=figsize, sharex=True, gridspec_kw=dict(hspace=0.12, wspace=0.12))
c = pd.read_csv(os.path.join(res, "construction.csv"))
c = c[(c.method == EST) & (c.N_over_n == RATIO)]
# construction -> (label, colour, marker, linestyle); linestyle from style.INTERVALS
O = S._OI
CONS = [("wald", "Wald", O["black"], "o"), ("t", "Student-$t$", O["sky"], "s"),
        ("boot_t", "bootstrap-$t$", O["orange"], "^"), ("wilson", "Wilson-type", O["green"], "D")]
DATA = [("ballots", "ballots"), ("forest", "forest"), ("galaxies", "galaxies"), ("sigmoid_bin_s1", "synthetic")]
for j, (ds, title) in enumerate(DATA):
    top, bot = ax[0, j], ax[1, j]
    S.nominal_decor(top); S.ratio_axis_decor(bot)
    for key, lab, col, mk in CONS:
        g = c[(c.dataset == ds) & (c.interval_type == key)].sort_values("n")
        ls = S.INTERVALS[key]
        fp = g.fp_demo.values.astype(bool)
        ok = g.cov_ok.values.astype(bool) & ~fp
        for a, y in ((top, g.coverage), (bot, g.width_ratio_vs_wald_same_method)):
            a.plot(g.n, y, ls=ls, color=col, lw=0.9, zorder=2)
            for sel, filled, al in ((ok, True, 1), (~ok & ~fp, False, 1), (fp, True, 0.3)):
                if sel.any():
                    a.plot(g.n[sel], y[sel], mk, ms=3.4, mfc=col if filled else "white", mec=col, mew=0.9, alpha=al, zorder=3)
    top.set_title(title, pad=3)
    top.set_ylim(0.90, 0.975); bot.set_ylim(0.9, 1.1)
    top.set_xscale("log"); bot.set_xscale("log")
    bot.set_xticks([30, 100, 300]); bot.set_xticklabels(["30", "100", "300"]); bot.minorticks_off()
    bot.set_xlabel("labeled $n$")
    top.tick_params(labelbottom=False)
    if j:
        top.tick_params(labelleft=False); bot.tick_params(labelleft=False)
ax[0, 0].set_ylabel("coverage"); ax[1, 0].set_ylabel("width vs Wald")
h = [Line2D([], [], marker=mk, ls=S.INTERVALS[k], color=col, ms=4, lw=0.9, label=lab) for k, lab, col, mk in CONS]
h.append(Line2D([], [], marker="o", ls="", color=O["black"], alpha=0.3, ms=4, label="finite-pop. demo"))
fig.legend(handles=h, loc="lower center", ncol=5, bbox_to_anchor=(0.5, -0.1), columnspacing=1.4, handletextpad=0.4)
S.check_min_font(fig)
fig.savefig(out)
print("wrote", out)

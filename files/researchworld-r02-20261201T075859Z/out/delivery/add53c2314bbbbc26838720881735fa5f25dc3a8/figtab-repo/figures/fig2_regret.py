"""Fig. 2 (claim C2): regret of each family's best member against the oracle region,
by boundary proximity of the cell, under Lebesgue (left) and Aitchison (right) measure.

Input: contrast_i_regret_synth.csv (cross-fitted best member per family: chosen on half of
the calibration redraws, evaluated on the other half; bootstrap 95 % CI over redraws) and
cells.csv (boundary proximity). One point per synthetic cell with an oracle (dir, ln, lt,
lmix) and family; no `mult` cells (no density, no oracle).
Regret is a difference of log-volumes (nats), drawn on a symlog axis. Where every redraw has
infinite Aitchison volume (metric balls reaching the boundary) the point is drawn on the
"inf" line at the top; hollow markers: only some redraws are finite and the mean is over those.
Usage: python figures/fig2_regret.py RESULTS_DIR OUTDIR
"""
import sys
import numpy as np
import matplotlib.pyplot as plt
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import style, common

results, out = sys.argv[1], sys.argv[2]
style.apply(exact_width=True)
c = common.read(results, "contrast_i_regret_synth.csv")
cells = common.read(results, "cells.csv")
c = c.merge(cells[["dataset", "bp_log10_min_mean"]], on="dataset")
c = c[(c.n_redraws >= 8) & c.measure.isin(["lebesgue", "aitchison"])]
fams = ["metric", "log-ratio", "density", "modifier"]
rng = np.random.default_rng(0)
offs = {f: (i - 1.5) * 0.012 for i, f in enumerate(fams)}   # tiny x offsets against overlap

fig, axes = plt.subplots(1, 2, figsize=(style.WIDTH_FULL_IN, 2.15), sharey=True)
TOP = 12.0
for ax, meas, title in zip(axes, ["lebesgue", "aitchison"],
                           ["Lebesgue reference measure", "Aitchison reference measure"]):
    d = c[c.measure == meas]
    for f in fams:
        g = d[d.family == f]
        x = g.bp_log10_min_mean.values + offs[f]
        fin = (g.frac_finite > 0).values
        full = (g.frac_finite == 1).values
        col, mk = style.FAMILY[f], style.MARKER[f]
        ax.errorbar(x[full], g.regret_mean.values[full],
                    yerr=[(g.regret_mean - g.regret_ci_lo).values[full],
                          (g.regret_ci_hi - g.regret_mean).values[full]],
                    fmt="none", ecolor=col, elinewidth=0.5, alpha=0.5, zorder=2)
        ax.plot(x[full], g.regret_mean.values[full], mk, color=col, ms=3.6, alpha=0.8,
                mec="none", ls="none", zorder=3)
        part = fin & ~full
        ax.plot(x[part], g.regret_mean.values[part], mk, mfc="none", mec=col, ms=3.8, mew=0.8,
                ls="none", zorder=3)
        inf = ~fin
        ax.plot(x[inf], np.full(inf.sum(), TOP), mk, color=col, ms=3.6, alpha=0.8, mec="none",
                ls="none", zorder=3)
    ax.axhline(0, color="k", lw=0.5)
    ax.axhline(TOP, color="#999999", lw=0.4, ls=":")
    ax.set_yscale("symlog", linthresh=0.25, linscale=0.6)
    ax.set_ylim(-0.3, 16)
    ax.set_yticks([0, 0.25, 0.5, 1, 2, 4, 8, TOP])
    ax.set_yticklabels(["0", "0.25", "0.5", "1", "2", "4", "8", "$\\infty$"])
    ax.minorticks_off()
    ax.set_xlabel(r"boundary proximity: median $\log_{10}\min_i\,\mathbb{E}[y_i|x]$")
    ax.set_title(title, loc="left")
    ax.grid(axis="y")
    ax.invert_xaxis()
axes[0].set_ylabel("regret of best member (nats)")
handles = [plt.Line2D([], [], marker=style.MARKER[f], color=style.FAMILY[f], ls="none", ms=4.5,
                      label=f) for f in fams]
fig.legend(handles=handles, loc="upper center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 1.0),
           handletextpad=0.2, columnspacing=1.2)
fig.tight_layout(w_pad=0.8, rect=[0, 0, 1, 0.9])
fig.savefig(f"{out}/fig2_regret.pdf")
common.sidecar(f"{out}/fig2_regret", results, ["contrast_i_regret_synth.csv", "cells.csv"],
               {"n_points": {m: int((c.measure == m).sum()) for m in ["lebesgue", "aitchison"]},
                "n_infinite_points": int(((c.measure == "aitchison") & (c.frac_finite == 0)).sum()),
                "n_partial_finite_points": int(((c.frac_finite > 0) & (c.frac_finite < 1)).sum()),
                "y_axis": "symlog linthresh 0.25; inf line at 12"})

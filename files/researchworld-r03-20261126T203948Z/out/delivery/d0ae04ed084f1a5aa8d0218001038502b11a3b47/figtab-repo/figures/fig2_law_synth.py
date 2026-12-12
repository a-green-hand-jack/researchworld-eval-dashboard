"""Fig 2 (C1, synthetic): the law on matrices with known spectrum and noise.

Reads results/law_pred_synthetic.csv and results/kstar_synthetic.csv (experiment-repo; 5 replicate
matrices per cell, N=200, random S). (a), (b): excess error E(k)-F vs k, log-log, one clean
(equal factors) and one dominant+tail cell; points = simulated mean over replicates with the min-max
band, lines = exact P_S averaged over random S and the closed form F d(k)/k, both with the true
parameters.
(c): k*_eps (eps = 5, 10, 20%) predicted vs simulated over every cell of kstar_synthetic.csv:
true-parameter exact vs simulated, and parameters estimated from the synthetic history (pred_fit)
vs the error realized by that fitted model (real_fit). Cells where either k* is not reached are dropped
and counted in the printed line.
"""
import os, sys
import numpy as np
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common
from style import COL, INK

CELLS = [("clean", 4, 0.20, "clean spectrum: 4 equal factors"),
         ("tail", 16, 0.20, "dominant factor + tail, $r=16$")]
a = common.parse(__doc__)
style.apply()
d = common.load(a.results, "law_pred_synthetic.csv")
kst = common.load(a.results, "kstar_synthetic.csv")
prelim = common.require_final(a.results, ["law_pred_synthetic.csv", "kstar_synthetic.csv"], a.preliminary)
fig, axs = plt.subplots(1, 3, figsize=(style.WIDTH_IN, 2.15))
for ax, (sp, r, s2, title) in zip(axs[:2], CELLS):
    x = d[(d.spectrum == sp) & (d.r == r) & (np.isclose(d.sigma2, s2))].sort_values("k")
    F = x.F
    ax.fill_between(x.k, np.clip(x.E_sim_lo - F, 1e-4, None), x.E_sim_hi - F, color=COL["grey"], alpha=.3, lw=0)
    ax.plot(x.k, x.E_sim - F, "o", ms=2.8, color=INK, label="simulated", zorder=3)
    ax.plot(x.k, x.E_pred_exact - F, "-", color=COL["blue"], label=r"exact, averaged over S")
    ax.plot(x.k, x.E_pred_closed - F, "--", color=COL["vermillion"], label=r"closed form $F\,d(k)/k$")
    k0, y0 = 20, float(np.interp(20, x.k, x.E_pred_exact - F))
    kk = np.array([x.k.min(), x.k.max()], float)
    ax.plot(kk, y0 * k0 / kk, ":", color=INK, lw=.8, label=r"slope $-1$")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_title(title); ax.set_xlabel(r"benchmarks run, $k$")
    ax.set_xticks([1, 10, 100]); ax.set_xticklabels(["1", "10", "100"])
axs[0].set_ylabel(r"excess error $E(k)-F$")
axs[0].legend(frameon=False, loc="lower left", handlelength=1.6)
ax = axs[2]
lo, hi = 3, 200
ax.plot([lo, hi], [lo, hi], "-", color=INK, lw=.6)
dropped = 0
for xc, yc, lab, c, mk in [("k_sim_median", "k_exact_median", "true params (exact)", COL["blue"], "o"),
                           ("k_real_fit_median", "k_pred_fit_median", "fitted from history", COL["vermillion"], "s")]:
    ok = kst[xc].notna() & kst[yc].notna()
    dropped += int((~ok).sum())
    ax.plot(kst[xc][ok], kst[yc][ok], mk, ms=3, color=c, mec="white", mew=.3, alpha=.9, label=lab)
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
ax.set_xticks([5, 20, 100]); ax.set_xticklabels(["5", "20", "100"])
ax.set_yticks([5, 20, 100]); ax.set_yticklabels(["5", "20", "100"])
ax.set_xlabel(r"$k$* simulated (realized for fit)")
ax.set_ylabel(r"$k$* predicted")
ax.set_title(r"$k$* over all cells")
ax.legend(frameon=False, loc="upper left", fontsize=style.MIN_PT, handletextpad=.2, borderaxespad=.1)
print(f"fig2 panel c: {dropped} (cell, eps) points dropped because a k* was not reached")
common.stamp(fig, prelim)
fig.tight_layout()
os.makedirs(a.outdir, exist_ok=True)
fig.savefig(os.path.join(a.outdir, "fig2_law_synth.pdf"))
common.provenance(a.results, a.outdir, "fig2_law_synth", ["law_pred_synthetic.csv", "kstar_synthetic.csv"])

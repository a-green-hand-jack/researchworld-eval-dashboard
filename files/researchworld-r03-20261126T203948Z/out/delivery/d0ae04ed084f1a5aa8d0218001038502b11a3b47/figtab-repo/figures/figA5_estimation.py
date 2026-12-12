"""Fig A5 (appendix, post hoc): the estimation term of the four-term attribution against r / M-tilde.

Reads results/c_vs_r_over_Mtilde.csv and c_kappa_fit.csv. Each point is one simulated matrix drawn from a fitted model
(32 matrices: rank r in {1, 2, 4, 8, 16}, history fractions 0.25, 0.5, 1; MTEB block60 and HELM-MMLU shapes); y = c = est_exp / sigma-squared,
the estimation term (excess error of the loadings fitted on the finite history, under the generating model) as a multiple of the
noise variance, per-benchmark targets, random selection, at the largest k; x = r / M-tilde with M-tilde the harmonic mean of the
column counts of the history. Lines through the origin: kappa fitted to all points and to r / M-tilde <= 0.1; kappa = 1 for reference.
"""
import os, sys
import numpy as np
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common
from style import COL, INK

a = common.parse(__doc__)
style.apply()
c = common.load(a.results, "c_vs_r_over_Mtilde.csv")
kf = common.load(a.results, "c_kappa_fit.csv")
prelim = common.require_final(a.results, ["c_vs_r_over_Mtilde.csv", "c_kappa_fit.csv"], a.preliminary)
c = c[(c.metric == "per_bench") & (c.sel == "random") & (c.k == c.kmax)]
fig, ax = plt.subplots(figsize=(style.WIDTH_IN * .62, 2.2))
for fam, mk, col, lab in (("block60", "o", COL["blue"], "MTEB shape"), ("helm_mmlu", "s", COL["orange"], "HELM shape")):
    d = c[c.family.str.endswith(fam)]
    ax.errorbar(d.r_over_Mtilde, d.c_exp, yerr=[d.c_exp - d.c_exp_lo, d.c_exp_hi - d.c_exp], fmt=mk, ms=3, color=col, mec="white", mew=.3,
                elinewidth=.5, alpha=.9, label=lab)
x = np.linspace(0, c.r_over_Mtilde.max() * 1.03, 50)
for _, r in kf.iterrows():
    sub = r["subset"]
    xs = x if sub == "all" else x[x <= 0.1]
    ax.plot(xs, r.kappa * xs, "-" if sub == "all" else "--", color=INK, lw=.9,
            label=rf"$\kappa={r.kappa:.2f}$, " + ("all points" if sub == "all" else r"$r/\tilde M\leq 0.1$"))
ax.plot(x, x, ":", color=COL["grey"], lw=.9, label=r"$\kappa=1$")
ax.set_xlabel(r"$r\,/\,\tilde M$"); ax.set_ylabel("estimation term / noise variance")
ax.set_ylim(0, None); ax.set_xlim(0, None)
ax.legend(frameon=False, loc="upper left", fontsize=style.MIN_PT, handlelength=1.6, borderaxespad=.1)
common.stamp(fig, prelim)
fig.tight_layout()
os.makedirs(a.outdir, exist_ok=True)
fig.savefig(os.path.join(a.outdir, "figA5_estimation.pdf"))
common.provenance(a.results, a.outdir, "figA5_estimation", ["c_vs_r_over_Mtilde.csv", "c_kappa_fit.csv"])

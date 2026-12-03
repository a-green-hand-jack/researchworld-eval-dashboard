"""Fig A4 (appendix, post hoc): four-term attribution of the error in simulations drawn from fitted models, as shares of E_exp.

Reads results/fourterm_terms.csv. E_exp = F_hist + floor bias (sigma^2 - F_hist) + law term (oracle - sigma^2) + estimation term
(E_exp - oracle), exact under the generating model (identity_resid < 1e-9). One stacked bar per simulated family (rank r on the
shape of block60 or of HELM-MMLU) at k = 10 and at the largest k, random selection, per-benchmark targets; bar height = share of E_exp.
Mean over the simulation seeds (10 for sim8:block60 and sim2:helm_mmlu, 3 for the others).
"""
import os, sys
import numpy as np
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common
from style import COL, INK

a = common.parse(__doc__)
style.apply()
ft = common.load(a.results, "fourterm_terms.csv")
prelim = common.require_final(a.results, ["fourterm_terms.csv"], a.preliminary)
ft = ft[(ft.metric == "per_bench") & (ft.sel == "random")].copy()
ft["F_hist_share_of_E"] = ft.F_hist / ft.E_exp
assert np.allclose(ft[["F_hist_share_of_E", "floor_bias_share_of_E", "law_term_share_of_E", "est_exp_share_of_E"]].sum(axis=1), 1, atol=1e-6)
TERMS = [("F_hist_share_of_E", "history floor F", COL["grey"]), ("floor_bias_share_of_E", "floor bias", COL["sky"]),
         ("law_term_share_of_E", "law term", COL["blue"]), ("est_exp_share_of_E", "estimation term", COL["orange"])]
PANELS = [("block60", "MTEB block60 shape", ["sim16", "sim8", "sim4"]), ("helm_mmlu", "HELM-MMLU shape", ["sim4", "sim2", "sim1"])]
fig, axs = plt.subplots(1, 2, figsize=(style.WIDTH_IN, 2.1), sharey=True)
w = .36
for ax, (mat, title, fams) in zip(axs, PANELS):
    for gi, f in enumerate(fams):
        d = ft[ft.family == f"{f}:{mat}"].sort_values("k")
        assert len(d) == 2
        for bi, (_, row) in enumerate(d.iterrows()):
            x = gi + (bi - .5) * (w + .04)
            bot = 0.0
            for col, lab, c in TERMS:
                ax.bar(x, row[col], bottom=bot, width=w, color=c, lw=0, label=lab if (gi == 0 and bi == 0 and mat == "block60") else None)
                bot += row[col]
            ax.text(x, 1.02, f"{int(row.k)}", ha="center", va="bottom", fontsize=style.MIN_PT, color=INK)
    ax.set_xticks(range(len(fams))); ax.set_xticklabels([f"rank {f[3:]}" for f in fams])
    ax.set_title(title, loc="left", pad=11)
    ax.set_ylim(0, 1); ax.set_xlim(-.6, len(fams) - .4)
    ax.set_yticks([0, .25, .5, .75, 1]); ax.set_yticklabels(["0", "25%", "50%", "75%", "100%"])
    ax.tick_params(axis="x", length=0)
axs[0].set_ylabel(r"share of $E$")
common.stamp(fig, prelim)
fig.subplots_adjust(left=.095, right=.995, top=.84, bottom=.30, wspace=.06)
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", bbox_to_anchor=(.5, 0.0), ncol=4, frameon=False, handlelength=1.2, columnspacing=1.4,
           borderaxespad=.2, borderpad=0)
os.makedirs(a.outdir, exist_ok=True)
fig.savefig(os.path.join(a.outdir, "figA4_fourterm.pdf"))
common.provenance(a.results, a.outdir, "figA4_fourterm", ["fourterm_terms.csv"])

"""Fig 3 (C2, C3): bias and SD of the Chin regression move apart with degree d (top row) and
with treatment probability p (bottom row); one column per mechanism class; DM bias dashed.
Input: cells.csv (contract). Usage: fig3_bias_sd.py DATA_DIR OUT_ROOT [--sigma-mult M] [--s S]
"""
import argparse
import pathlib

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import common
import style

p = argparse.ArgumentParser()
p.add_argument("data"); p.add_argument("out")
p.add_argument("--sigma", type=float, default=0.5)
p.add_argument("--s", type=float, default=0.5)
p.add_argument("--p0", type=float, default=0.5, help="p held fixed in the d row")
p.add_argument("--d0", type=int, default=20, help="d held fixed in the p row")
a = p.parse_args()

style.apply()
cells, meta = common.load(a.data, "cells")
c3 = pd.read_csv(pathlib.Path(a.data) / "claims" / "c3_p_dependence.csv")      # p grid incl. the fine 0.35-0.65 values of run pfine_ (same estimates at the shared p)
c3 = c3[(c3.estimator == "chin") & (c3.mechanism == "c") & (c3.d_target == a.d0)].sort_values("p")
zero = pd.read_csv(pathlib.Path(a.data) / "claims" / "c3_minimisers.csv")
zero = zero[(zero.mechanism == "c") & (zero.d == a.d0)].iloc[0]                  # measured zero of the (c) bias on the fine grid
pred = pd.read_csv(pathlib.Path(a.data) / "bias_prediction.csv")               # exact predicted bias per cell (analysis), finite-n centring
pred = pred[(pred.graph == "SBM") & np.isclose(pred.s, a.s) & pred.run_id.str.match(r"(core|pfine)_SBM_n3000_")].drop_duplicates(["mechanism", "d_target", "p"])
base = common.core(cells, s=a.s, sigma=a.sigma)
chin, dm = base[base.estimator == "Chin"], base[base.estimator == "DM"]

# panels group the mechanisms that share the specification error of the Chin regression
classes = [("linear", ["a", "b"], {"a": "a: fraction", "b": "b: count"}), ("saturating", ["c"], {"c": "c: saturating"}),
           ("threshold", ["d"], {"d": "d: threshold"}), ("multi-hop / interaction", ["e", "f"], {"e": "e: multi-hop", "f": "f: interaction"})]
fig, axs = plt.subplots(2, 4, figsize=(style.TEXTWIDTH, 3.3), sharey="row")
for r, (xcol, fixed, xlab) in enumerate([("mean_degree", ("p", a.p0), "mean degree $d$"),
                                         ("p", ("mean_degree", a.d0), "treated share $p$")]):
    for c, (cls, mechs, ttl) in enumerate(classes):
        ax = axs[r, c]
        for m in mechs:
            sub = chin[(chin.mechanism == m) & np.isclose(chin[fixed[0]], fixed[1])].sort_values(xcol)
            mk = common.MECH_MARK[m]
            bs = sub
            if xcol == "p" and m == "c":
                assert np.allclose(c3[c3.p.isin(sub.p.round(2))].bias.to_numpy(), sub.bias.to_numpy())   # same cells at the shared p
                bs = c3
            ax.errorbar(bs[xcol], bs.bias, yerr=[bs.bias - bs.bias_mc_lo, bs.bias_mc_hi - bs.bias],
                        color=style.BIAS_COLOR, marker=mk, ms=3.5, lw=1.2, capsize=1.5, elinewidth=0.7,
                        label=None)
            ax.errorbar(sub[xcol], sub.sd, yerr=[sub.sd - sub.sd_mc_lo, sub.sd_mc_hi - sub.sd],
                        color=style.SD_COLOR, marker=mk, ms=3.5, lw=1.2, capsize=1.5, elinewidth=0.7,
                        mfc="white", label=None)
            ax.plot([], [], color="k", marker=mk, ls="", ms=3.5, label=m)
            pr = pred[(pred.mechanism == m) & np.isclose(pred[{"mean_degree": "p", "p": "d_target"}[xcol]], fixed[1])].sort_values({"mean_degree": "d_target", "p": "p"}[xcol])
            if xcol == "mean_degree":
                pr = pr.rename(columns={"d_target": "mean_degree"})
            ax.plot(pr[xcol], pr.pred_bias_finite_n, color="k", ls=(0, (1, 1.5)), lw=1.0, zorder=4)   # exact prediction of the bias
            if xcol == "p" and m == "c":
                ax.errorbar(zero.p_bias_zero, 0, xerr=[[zero.p_bias_zero - zero.p_bias_zero_lo], [zero.p_bias_zero_hi - zero.p_bias_zero]], marker="D", ms=4.2,
                            mfc="white", mec="k", mew=0.8, color="k", elinewidth=0.8, capsize=1.5, zorder=5)
            d_ = dm[(dm.mechanism == m) & np.isclose(dm[fixed[0]], fixed[1])].sort_values(xcol)
            ax.plot(d_[xcol], d_.bias, color="0.3", ls="--", lw=0.9, label="DM bias" if m == "a" else None)
        ax.axhline(0, color="0.5", lw=0.6)
        if xcol == "mean_degree":
            ax.set_xscale("log"); ax.set_xticks([5, 20, 80]); ax.set_xticklabels(["5", "20", "80"])
            ax.minorticks_off()
        if xcol == "p":
            ax.set_xticks([0.1, 0.5, 0.9])
        ax.set_xlabel(xlab)
        if r == 0:
            sym = {"o": "\u25cf", "s": "\u25a0", "^": "\u25b2"}
            ax.set_title("\n".join(f"{ttl[m]} {sym[common.MECH_MARK[m]]}" for m in mechs), fontsize=style.MIN_PT, pad=3)
        if c == 0:
            ax.set_ylabel("bias, SD (units of $\\tau$)")
    axs[r, 0].text(-0.34, 1.02, "AB"[r], transform=axs[r, 0].transAxes, fontweight="bold")
from matplotlib.lines import Line2D
h = [Line2D([], [], color=style.BIAS_COLOR, marker="o", ms=3.5), Line2D([], [], color=style.SD_COLOR, marker="o", mfc="white", ms=3.5),
     Line2D([], [], color="0.3", ls="--", lw=0.9), Line2D([], [], color="k", ls=(0, (1, 1.5)), lw=1.0), Line2D([], [], color="k", marker="D", ms=4.2, mfc="white", mec="k", mew=0.8, ls="")]
fig.legend(h, ["bias", "SD", "bias of DM", "predicted bias", "(c) zero of bias"], loc="lower center",
           ncol=5, columnspacing=0.9, handletextpad=0.4, frameon=False, bbox_to_anchor=(0.5, -0.06))
fig.tight_layout()
style.check_min_type(fig)
o = common.out_dir(meta, a.out)
style.save(fig, o / "fig3_bias_sd.pdf")
base[base.estimator.isin(["Chin", "DM"])].to_csv(o / "fig3_bias_sd.csv", index=False)
pred.to_csv(o / "fig3_bias_sd_predicted.csv", index=False)   # dotted lines: exact predicted bias
c3.to_csv(o / "fig3_bias_sd_c_fine_p.csv", index=False)         # row B, mechanism (c): the fine-grid points drawn
zero.to_frame().T.to_csv(o / "fig3_bias_sd_c_zero.csv", index=False)   # the diamond: measured zero of the (c) bias

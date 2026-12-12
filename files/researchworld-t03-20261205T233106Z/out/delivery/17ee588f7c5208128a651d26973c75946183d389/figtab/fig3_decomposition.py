"""Fig 3: what a single default run gets wrong (claim C6), on the settings where the library default is stochastic.

Usage: python3 fig3_decomposition.py CELL_SUMMARY.csv DECOMPOSITION.csv OUTPUT.pdf
Inputs (experiment-repo `results/`): cell_summary.csv (protocol F, library-default row, exact_by_construction = 0),
decomposition.csv (protocol R vs F at the same m; background term, drawn only where the cell has it).
(a) relative L2 error of one run split into run-to-run noise (c6_noise_rel), bias of the repeat mean (c6_bias_rel) and, where
protocol R exists at that budget, background variation (background_excess_rel); (b) for shap_default the three entries (right margin: lim_runtorun_rel_spread, how noisy phi_lim itself is): share of
instances adequate against phi* (with CI), against phi_lim, and phi_lim itself against phi* (lim_*). Cells without a value are blank.
"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style

style.apply()
C = style.COLOR
cs_path, dec_path, out = sys.argv[1:4]
cs = pd.read_csv(cs_path)
cs = cs[(cs.protocol == "F") & (cs.is_default == 1) & (cs.exact_by_construction == 0) & (cs.complete == 1)]
try:
    dec = pd.read_csv(dec_path)
    cs = cs.merge(dec[["dataset", "model", "explainer", "m", "background_excess_rel"]], on=["dataset", "model", "explainer", "m"], how="left")
except FileNotFoundError:
    cs["background_excess_rel"] = np.nan
keys = [(d, m) for d in style.LEVEL_LABEL for m in style.MODEL_LABEL if ((cs.dataset == d) & (cs.model == m)).any()]
y = {k: i for i, k in enumerate(keys)}
fig, (a, b) = plt.subplots(1, 2, figsize=(style.placed(0.9), 0.36 * len(keys) + 1.15), sharey=True,
                           gridspec_kw=dict(wspace=0.08))
TERMS = [("c6_noise_rel", "noise", C["lr"], "o"), ("c6_bias_rel", "bias of repeat mean", C["rf"], "s"),
         ("background_excess_rel", "background", C["mlp"], "^")]
for ex, off, fill in (("shap_default", -0.17, True), ("shap_l1off", 0.17, False)):
    g = cs[cs.explainer == ex]
    yy = np.array([y[(r.dataset, r.model)] for r in g.itertuples()]) + off
    for col, _, c, mk in TERMS:
        if col in g:
            a.plot(g[col], yy, ls="none", marker=mk, ms=4, mfc=c if fill else "white", mec=c, mew=0.9)
g = cs[cs.explainer == "shap_default"]
yy = np.array([y[(r.dataset, r.model)] for r in g.itertuples()])
ENT = [("frac_adequate", "ci_lo", "ci_hi", -0.2, "vs $\\phi^\\ast$", "black", "o"),
       ("lim_frac_adequate", "lim_ci_lo", "lim_ci_hi", 0.0, "vs $\\phi_{\\lim}$", "#666666", "s"),
       ("lim_vs_star_frac_adequate", None, None, 0.2, "$\\phi_{\\lim}$ vs $\\phi^\\ast$", "black", "D")]
for col, lo, hi, off, _, c, mk in ENT:
    if col not in g:
        continue
    v = g[col]
    xe = [v - g[lo], g[hi] - v] if lo else None
    b.errorbar(v, yy + off, xerr=xe, ls="none", marker=mk, ms=3.8, capsize=1.2, lw=0.9, color=c)
a.set_yticks(range(len(keys)))
a.set_yticklabels([f"{style.SHORT_LABEL[d]} {style.MODEL_LABEL[m]}" for d, m in keys]); a.invert_yaxis()
a.set_xlabel("relative error of one run", labelpad=1); b.set_xlabel("share of instances adequate", labelpad=1)
a.set_xlim(left=0); b.set_xlim(-0.03, 1.03)
b.axvline(0.9, color="black", lw=0.5); b.axvline(0.5, color="black", lw=0.5)
ha = [Line2D([], [], ls="none", marker=mk, mfc=c, mec=c, ms=4, label=l) for _, l, c, mk in TERMS]
ha += [Line2D([], [], ls="none", marker="o", mfc="white", mec="black", ms=4, label="open: shap_l1off")]
hb = [Line2D([], [], ls="none", marker=mk, color=c, ms=3.8, label="shap_default " + l if i == 0 else l)
      for i, (_, _, _, _, l, c, mk) in enumerate(ENT)]
H = fig.get_figheight()
fig.legend(handles=ha, loc="lower left", bbox_to_anchor=(0.0, 0.0), frameon=False, fontsize=style.MIN_PT,
           handletextpad=0.3, borderaxespad=0.1)
fig.legend(handles=hb, loc="lower left", bbox_to_anchor=(0.5, 0.0), frameon=False, fontsize=style.MIN_PT,
           handletextpad=0.3, borderaxespad=0.1)
if "lim_runtorun_rel_spread" in g:   # how noisy phi_lim itself is: relative distance between two independent runs at the phi_lim budget
    tr = b.get_yaxis_transform()
    for r in g.itertuples():
        if np.isfinite(r.lim_runtorun_rel_spread):
            b.text(1.03, y[(r.dataset, r.model)], f"{r.lim_runtorun_rel_spread:.2f}", transform=tr, ha="left", va="center", fontsize=style.MIN_PT, clip_on=False)
    b.text(1.03, -0.95, "$\\phi_{\\lim}$\nspread", transform=tr, ha="left", va="center", fontsize=style.MIN_PT, clip_on=False, linespacing=0.9)
for ax in (a, b):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
fig.subplots_adjust(left=0.2, right=0.91, top=1 - 0.28 / H, bottom=1.15 / H, wspace=0.08)
fig.savefig(out)

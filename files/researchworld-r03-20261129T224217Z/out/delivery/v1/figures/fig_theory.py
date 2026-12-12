"""fig_theory (claims C3, C4): (a) share of (synthetic cell, k) pairs whose measured RMSE is within 10% of each closed-form
prediction (the 336 declared pairs, one cell with unequal psi; lighter bars: the 252 equal-psi pairs; rank chosen by cross-validation; dotted line = the pre-declared 0.90 criterion of H5);
(b) median relative gap of the fitted-spectrum forecast on the real matrices by split type (dotted line = the 0.20 threshold of H1).
Reads synthetic_h5_summary.csv, h1.csv."""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common

W, H = style.apply("full", aspect=0.42)
s = common.read("synthetic_h5_summary.csv"); h = common.read("h1.csv")
fig, (a, b) = plt.subplots(1, 2, figsize=(W, H), gridspec_kw=dict(width_ratios=[1, 1.25], wspace=0.35))
s = s[s.rank_mode == "cv"]
P = [("plugin", "plug-in"), ("corr", "fin.-$M$"), ("trunc", "trunc."), ("bayes", "Bayes")]
full = s[s.includes_unequal_psi_cells.astype(bool)].set_index("prediction").loc[[p for p, _ in P]]
eq = s[~s.includes_unequal_psi_cells.astype(bool)].set_index("prediction").loc[[p for p, _ in P]]
x = np.arange(len(P)); bw = 0.38
a.bar(x - bw / 2, full.frac_pass, color=["#999999" if not ok else "#009E73" for ok in full.H5_passes], width=bw)
a.bar(x + bw / 2, eq.frac_pass, color=["#999999" if not ok else "#009E73" for ok in eq.H5_passes], width=bw, alpha=0.45)
for i, v in enumerate(full.frac_pass): a.text(i - bw / 2, v + 0.01, f"{v:.2f}", ha="center", fontsize=7)
a.axhline(0.9, color="k", lw=0.7, ls=":"); a.set_ylim(0.6, 1.02)
a.set_xticks(range(len(P))); a.set_xticklabels([l for _, l in P]); a.set_ylabel("share within 10%")
a.set_title("(a) synthetic grid (336 pairs)", loc="left", fontsize=8)
NM = {("mteb", "A"): "MTEB A", ("mteb", "B"): "MTEB B", ("oll_v1", "dense"): "OLL v1"}
SP = {"random": ("#0072B2", "o"), "family": ("#E69F00", "s"), "temporal": ("#D55E00", "^")}
labs = [k for k in NM if k in set(zip(h.matrix, h.setting))]
for i, key in enumerate(labs):
    for j, (sp, (c, mk)) in enumerate(SP.items()):
        x = h[(h.matrix == key[0]) & (h.setting == key[1]) & (h.split_type == sp)]
        if not len(x): continue
        x = x.iloc[0]
        b.scatter(x.median_rel_gap_finiteM, -i + (1 - j) * 0.2, marker=mk, s=20, color=c, facecolor=c if x.n_splits >= 20 else "none", lw=0.9, zorder=3)
b.axvline(0.2, color="k", lw=0.7, ls=":")
b.set_yticks(-np.arange(len(labs))); b.set_yticklabels([NM[k] for k in labs]); b.set_xlim(0, 1.06 * h.median_rel_gap_finiteM.max())
b.set_xlabel("median relative gap, forecast vs measured"); b.set_title("(b) fitted-spectrum forecast, real matrices", loc="left", fontsize=8)
from matplotlib.lines import Line2D
hd = [Line2D([], [], marker=mk, ls="", color=c, ms=4, label=sp) for sp, (c, mk) in SP.items()] + [Line2D([], [], marker="o", ls="", mfc="none", color="0.3", ms=4, label="<20 splits")]
b.legend(handles=hd, fontsize=7, loc="lower right", handletextpad=0.2, labelspacing=0.2, borderaxespad=0.2)
style.save(fig, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig_theory.pdf"))

"""Appendix figure: per-instance distribution of the budget at which an instance first becomes adequate (B_90 per instance).

Usage: python3 figA1_b90.py CELL_CURVES.csv CELL_SUMMARY.csv OUTPUT.pdf
Inputs (experiment-repo `results/`): cell_curves.csv (protocol F rows: inst_B90_m_q10 / _q50 / _q90 in coalitions m, inf = not reached on the
grid; share_inst_censored), cell_summary.csv (largest budget on each cell's grid). B = (m+1)*100+1 rows.
One row per dataset x model; dot = median instance, bar = 10th to 90th percentile instance; an open triangle at the right edge = the
percentile is beyond the grid (censored), with the share of instances never adequate printed at the right.
"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style

style.apply()
C = style.COLOR
cc_path, cs_path, out = sys.argv[1:4]
cc = pd.read_csv(cc_path)
cc = cc[(cc.protocol == "F") & (cc.complete == 1)]
cs = pd.read_csv(cs_path)
gmax = cs[(cs.protocol == "F") & (cs.complete == 1)].groupby(["dataset", "model", "explainer"]).rows_B.max()
B = lambda m: (m + 1) * 100 + 1
keys = [(d, m) for d in ("german", "german_oh", "arrhythmia", "pima", "gmsc", "acs") for m in style.MODEL_LABEL
        if ((cc.dataset == d) & (cc.model == m)).any()]
y = {k: i for i, k in enumerate(keys)}
fig, ax = plt.subplots(figsize=(style.placed(0.9), 0.2 * len(keys) + 1.1))
for ex, off, fill in (("shap_default", -0.17, True), ("shap_l1off", 0.17, False)):
    for r in cc[cc.explainer == ex].itertuples():
        yy = y[(r.dataset, r.model)] + off
        top = gmax[(r.dataset, r.model, ex)]
        q = [B(v) if np.isfinite(v) else np.inf for v in (r.inst_B90_m_q10, r.inst_B90_m_q50, r.inst_B90_m_q90)]
        x = [min(v, top * 1.25) for v in q]
        ax.plot([x[0], x[2]], [yy, yy], color=C[r.model], lw=1.6, solid_capstyle="butt")
        if np.isfinite(q[1]):
            ax.plot(x[1], yy, marker=style.MARKER[r.model], ms=3.8, mfc=C[r.model] if fill else "white", mec=C[r.model], mew=0.9)
        if not np.isfinite(q[2]):
            ax.plot(top * 1.25, yy, marker=">", ms=4, mfc="white", mec=C[r.model], mew=0.9)
        if r.share_inst_censored > 0:
            ax.text(1.02, yy, f"{r.share_inst_censored:.2f}", transform=ax.get_yaxis_transform(), fontsize=style.MIN_PT, va="center",
                    color="black" if fill else C["grey"])
ax.text(1.02, -0.65, "share never\nadequate", transform=ax.get_yaxis_transform(), fontsize=style.MIN_PT, va="bottom")
ax.set_xscale("log"); ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v / 1000:g}k")); ax.set_yticks(range(len(keys)))
ax.set_yticklabels([f"{style.SHORT_LABEL[d]} {style.MODEL_LABEL[m]}" for d, m in keys]); ax.invert_yaxis()
ax.xaxis.set_minor_formatter(plt.NullFormatter())
ax.set_xlabel("budget $B$ (rows to predict) at which an instance first reaches adequacy 0.9", labelpad=1)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
h = [Line2D([], [], ls="none", marker="o", mfc="black", mec="black", ms=4, label="median instance (shap_default)"),
     Line2D([], [], ls="none", marker="o", mfc="white", mec="black", ms=4, label="open: shap_l1off"),
     Line2D([], [], color="black", lw=1.6, label="10th to 90th percentile"),
     Line2D([], [], ls="none", marker=">", mfc="white", mec="black", ms=4, label="beyond the grid")]
fig.legend(handles=h, loc="lower center", ncol=2, frameon=False, fontsize=style.MIN_PT, columnspacing=1.0, handletextpad=0.4, borderaxespad=0.1)
H = fig.get_figheight()
fig.subplots_adjust(left=0.2, right=0.86, top=1 - 0.2 / H, bottom=0.95 / H)
fig.savefig(out)

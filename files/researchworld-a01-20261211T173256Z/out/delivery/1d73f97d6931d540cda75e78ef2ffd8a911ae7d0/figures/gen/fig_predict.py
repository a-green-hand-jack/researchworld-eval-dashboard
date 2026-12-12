"""Paper slot fig_predict (claim C6, test R3): what predicts the price within a rule. Target of the regression: log(depth/m) at B=100 on the Open LLM Leaderboard
benchmark board (OLLB-6, 299 targets; 296 for plurality). (a) R^2 of the gap to the incumbent alone: HELM coefficients applied unchanged (the pre-registered test),
intercept re-estimated on the test board, and fitted within the test board (grouped 5-fold CV by model family), and of gap + dispersion + headroom fitted within the board.
(b) Increase of the CV R^2 from the added predictors, with its 95% CI. Values below -1 are clipped at the axis edge and printed.
Input: analysis/e4.csv (OLLB-37 columns are written to fig_predict.csv, not drawn). Usage: fig_predict.py OUT_DIR [RESULTS_DIR]"""
import sys, os, json
import numpy as np, pandas as pd
import style; from style import *
from data import *

out = sys.argv[1]; res = results_dir(sys.argv[2] if len(sys.argv) > 2 else None)
e = rd(res, "analysis/e4.csv"); g = e[e.spec == "gap"].set_index("rule")
rules = ["borda", "median", "min", "copeland", "plurality"]      # the mean is exact by construction (R^2 = 1)
LO = -1.0
ser = [("r2_heldout_olb6", "HELM coefficients, unchanged", "o", "none"),
       ("r2_shift_olb6", "intercept re-estimated", "s", "none"),
       ("r2_cvgap_olb6", "refit on the board: gap alone", "o", "#0072B2"),
       ("r2_cvfull_olb6", "refit: gap + dispersion + headroom", "D", "#D55E00")]
fig, (a, b) = plt.subplots(1, 2, figsize=(COL, 3.0), width_ratios=[2.15, 1], sharey=True, layout="constrained")
dy = np.array([-0.3, -0.1, 0.1, 0.3]); yy = np.arange(len(rules))
for k, (col, lab, mk, fc) in enumerate(ser):
    for i, r in enumerate(rules):
        v = g.loc[r, col]; y = i + dy[k]; c = "0.25" if k < 2 else ("#0072B2" if k == 2 else "#D55E00")
        mfc = "white" if k < 2 else c
        if col in ("r2_heldout_olb6", "r2_shift_olb6"):
            lo, hi = g.loc[r, col + "_lo"], g.loc[r, col + "_hi"]
            a.plot([max(lo, LO), max(min(hi, 1.0), LO)], [y, y], color=c, lw=0.8)
        if v < LO:
            a.plot(LO, y, marker="<", ms=3.2, mfc=mfc, mec=c, mew=0.7, ls="none", label=lab if i == 0 else None)
            a.text(LO + 0.07, y, (f"${v:.1f}$" if v > -100 else f"${v:.0f}$"), fontsize=FS, va="center", ha="left", color=c, bbox=dict(fc="white", ec="none", pad=0.4))
        else:
            a.plot(v, y, marker=mk, ms=3.2, mfc=mfc, mec=c, mew=0.7, ls="none", label=lab if i == 0 else None)
a.axvline(0.9, color="0.4", lw=0.7, ls=(0, (3, 2)))
a.set_xlim(LO - 0.04, 1.04); a.set_xticks([-1, -0.5, 0, 0.5, 1]); a.set_xticklabels(["$-1$", "$-0.5$", "0", "0.5", "1"])
a.set_yticks(yy); a.set_yticklabels([rl(r) for r in rules]); a.set_ylim(len(rules) - 0.5, -0.5)
a.axhline(0, color="none"); a.set_xlabel(r"$R^2$ of log price"); a.grid(axis="y", visible=False)
for i in range(len(rules) - 1): a.axhline(i + 0.5, color="0.9", lw=0.4)
panel_label(a, "(a)", dx=-0.33)
h, l = a.get_legend_handles_labels()
fig.legend(h, l, loc="outside lower center", ncol=2, fontsize=FS, handletextpad=0.1, columnspacing=0.6, borderpad=0.1, labelspacing=0.15)
for i, r in enumerate(rules):
    d, lo, hi = g.loc[r, "dcv_olb6"], g.loc[r, "dcv_olb6_lo"], g.loc[r, "dcv_olb6_hi"]
    b.plot([lo, hi], [i, i], color="#D55E00", lw=0.9); b.plot(d, i, "D", ms=3.2, color="#D55E00")
b.axvline(0, color="0.4", lw=0.6); b.set_xlim(-0.04, 0.72); b.set_xticks([0, 0.25, 0.5]); b.set_xticklabels(["0", "0.25", "0.5"])
b.set_xlabel(r"gain in CV $R^2$"); b.grid(axis="y", visible=False); b.tick_params(axis="y", length=0)
for i in range(len(rules) - 1): b.axhline(i + 0.5, color="0.9", lw=0.4)
panel_label(b, "(b)", dx=-0.1)
save(fig, os.path.join(out, "fig_predict.pdf"))
cols = [c for c in e.columns if c.endswith("olb_fine") or "olb_fine_" in c]
e[e.spec == "gap"][["rule", "n_fit", "r2_fit", "r2_cv_fam", "n_olb6", "corr_gap_olb6"] + [c for c in e.columns if "olb6" in c and c != "n_olb6" and c != "corr_gap_olb6"] + cols].to_csv(os.path.join(out, "fig_predict.csv"), index=False)
json.dump(provenance(res), open(os.path.join(out, "fig_predict.json"), "w"), indent=1)

"""fig_shift (C7, C4): (a) coverage of the nominal-90% intervals under random / family / temporal splits, model-based Gaussian
vs split-conformal (MTEB A, greedy + factor posterior); (b) chosen k of each stopping rule vs the k needed for 90% of test models
to be within 25% of the floor (cells without a needed k on the grid are omitted). Reads shift.csv, stopping.csv."""
import os, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common

W, H = style.apply("full", aspect=0.52)
sh = common.read("shift.csv")
st = common.read("stopping.csv")
fig, (a, b) = plt.subplots(1, 2, figsize=(W, H), gridspec_kw=dict(width_ratios=[1, 1.15], wspace=0.9))
d = sh[(sh.matrix == "mteb") & (sh.setting == "A") & (sh.selector == "greedyA")]
COL = {"random": "#0072B2", "family": "#E69F00", "temporal": "#D55E00"}
for sp, c in COL.items():
    x = d[d.split_type == sp].sort_values("k")
    a.errorbar(x.k, x.cover90, yerr=[x.cover90 - x.cover90_lo, x.cover90_hi - x.cover90], color=c, marker="o", ms=3, lw=1.1, capsize=0)
    a.plot(x.k, x.cover90_conf, color=c, marker="s", mfc="none", ms=3.5, ls="--", lw=1.0)
a.axhline(0.9, color="k", lw=0.6, ls=":")
a.set_xlabel("benchmarks run, $k$"); a.set_ylabel("coverage of 90% intervals"); a.set_ylim(0.65, 0.95)
a.set_title("(a) coverage, MTEB A", loc="left", fontsize=8)
hd = [Line2D([], [], color=c, label=f"{sp}") for sp, c in COL.items()]
hd += [Line2D([], [], color="0.3", marker="o", ms=3, label="Gaussian"), Line2D([], [], color="0.3", marker="s", mfc="none", ms=3.5, ls="--", label="conformal")]
a.legend(handles=hd, fontsize=7, loc="upper left", bbox_to_anchor=(0, -0.25), ncol=2, handlelength=1.6, columnspacing=0.8, labelspacing=0.25)
# (b) chosen k vs the k that would have been needed (90% of test models within tolerance), tolerance 25% above the floor
t = st[(st.tolerance_rel_to_floor == 0.25) & st.rule.isin(["model_finiteM", "conformal"])].copy()
MK = {("mteb", "random"): "o", ("mteb", "family"): "s", ("mteb", "temporal"): "^", ("oll_v1", "random"): "o", ("oll_v1", "family"): "s", ("oll_v1", "temporal"): "^"}
RC = {"model_finiteM": "#7f7f7f", "conformal": "#009E73"}
b.plot([0.8, 40], [0.8, 40], color="k", lw=0.6, ls=":")
for x in t.itertuples():
    if np.isnan(x.median_k_hat) or np.isnan(x.median_k_true_90): continue
    full = x.frac_splits_stopped >= 0.5
    b.scatter(x.median_k_true_90, x.median_k_hat, s=20 if x.matrix == "mteb" else 20, marker=MK[(x.matrix, x.split_type)], edgecolor=RC[x.rule], facecolor=RC[x.rule] if full else "none", lw=0.9, zorder=3)
    if x.matrix == "oll_v1": b.scatter(x.median_k_true_90, x.median_k_hat, s=3, marker=".", color="k", zorder=4)
b.set_xscale("log"); b.set_yscale("log"); b.set_xlim(2.5, 45); b.set_ylim(0.8, 45)
b.set_xticks([3, 5, 10, 20, 40]); b.set_xticklabels(["3", "5", "10", "20", "40"]); b.set_yticks([1, 3, 10, 30]); b.set_yticklabels(["1", "3", "10", "30"])
b.minorticks_off()
b.set_xlabel("$k$ needed (median over splits)"); b.set_ylabel("$k$ chosen by the rule")
b.set_title("(b) stopping at 25% above $E_F$", loc="left", fontsize=8)
hb = [Line2D([], [], marker="o", ls="", color=RC["model_finiteM"], ms=4, label="model-based (finite-$M$)"), Line2D([], [], marker="o", ls="", color=RC["conformal"], ms=4, label="conformal"),
      Line2D([], [], marker="o", ls="", mfc="none", color="0.3", ms=4, label="stopped in <50% of splits"),
      Line2D([], [], marker="o", ls="", color="0.3", ms=4, label="random split"), Line2D([], [], marker="s", ls="", color="0.3", ms=4, label="family"), Line2D([], [], marker="^", ls="", color="0.3", ms=4, label="temporal"),
      Line2D([], [], marker=".", ls="", color="k", ms=3, label="dot: Open LLM v1")]
b.legend(handles=hb, fontsize=7, loc="upper left", bbox_to_anchor=(0.0, -0.25), ncol=1, handletextpad=0.2, labelspacing=0.2)
style.save(fig, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig_shift.pdf"))

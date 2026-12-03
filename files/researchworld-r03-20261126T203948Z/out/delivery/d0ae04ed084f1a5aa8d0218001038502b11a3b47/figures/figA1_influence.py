"""Fig A1 (appendix, C1/C3): how much of the mean error is a few test models.

Reads results/influence.csv (family split, greedy A selection, PPCA inference): per k the mean over test models (the
quantity every other figure shows), the mean without the single most influential test model, the 10%-trimmed mean and the
median, all divided by F_hist (results/kstar.csv, floor_type F_hist, per-benchmark targets, random20). Line at 1 = floor.
The named top model and its share of the summed error at the largest k are printed in the panel title.
"""
import os, sys
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common
from style import COL, INK

a = common.parse(__doc__)
style.apply()
inf = common.load(a.results, "influence.csv")
ks = common.load(a.results, "kstar.csv")
prelim = common.require_final(a.results, ["influence.csv", "kstar.csv"], a.preliminary)
STAT = [("mean", "mean over test models", COL["black"], "-"), ("mean_wo_top", "mean without top model", COL["vermillion"], "--"),
        ("trimmed10", "10%-trimmed mean", COL["green"], "-."), ("median", "median", COL["blue"], ":")]
NAME = {"block60": "MTEB block60", "helm_mmlu": "HELM MMLU"}
fig, axs = plt.subplots(1, 2, figsize=(style.WIDTH_IN, 2.7), sharey=True)
for ax, m in zip(axs, NAME):
    F = float(ks[(ks.matrix == m) & (ks.split == "family") & (ks.target_set == "random20") & (ks.metric == "per_bench")
                 & (ks.floor_type == "F_hist")].floor.iloc[0])
    d = inf[(inf.matrix == m) & (inf.split == "family") & (inf.sel == "greedyA") & (inf.arm == "ppca")].sort_values("k")
    for col, lab, c, ls in STAT:
        ax.plot(d.k, d[col] / F, ls, color=c, label=lab)
    ax.axhline(1, color=INK, lw=.6)
    last = d.iloc[-1]
    top = last.top_model if len(str(last.top_model)) < 18 else str(last.top_model).split("__")[-1][:14] + "…"
    ax.set_title(f"{NAME[m]}\ntop model {top}: {100 * last.top_share_of_sum:.0f}% of summed error at $k={int(last.k)}$", fontsize=style.MIN_PT)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xticks([1, 3, 10, 30]); ax.set_xticklabels(["1", "3", "10", "30"])
    ax.set_yticks([.5, 1, 2, 4]); ax.set_yticklabels(["0.5", "1", "2", "4"]); ax.minorticks_off()
    ax.set_xlabel(r"benchmarks run, $k$")
axs[0].set_ylabel(r"error $/\ F$")
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=4, frameon=False, columnspacing=1.0, handlelength=1.8)
common.stamp(fig, prelim)
fig.tight_layout(rect=(0, .09, 1, 1))
os.makedirs(a.outdir, exist_ok=True)
fig.savefig(os.path.join(a.outdir, "figA1_influence.pdf"))
common.provenance(a.results, a.outdir, "figA1_influence", ["influence.csv", "kstar.csv"])

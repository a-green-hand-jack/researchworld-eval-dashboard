"""Fig 5 (C3, C4): where few-benchmark prediction holds and whether its intervals are calibrated.

Top: error / floor F_hist at k = 5 and k = 10 (greedy A selection, PPCA inference) for each condition of conditions.csv:
split, share of the history missing (random or score-dependent masking), MTEB task set, held-out target category (one dot per
category, no interval). Dots = mean, bars = 95% family-clustered bootstrap CI, log axis; the reference at 1 is the history floor.
Synthetic rank/noise rows and the negative controls are in Tab 4 (appendix).
Fig A3 (figA3_coverage.pdf): empirical coverage of the nominal-90% PPCA predictive interval on the held-out cells vs k.
"""
import os, sys
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common
from style import COL, INK

a = common.parse(__doc__)
style.apply()
c = common.load(a.results, "conditions.csv")
cov = common.done_rows(common.load(a.results, "coverage.csv"))
prelim = common.require_final(a.results, ["conditions.csv", "coverage.csv"], a.preliminary)
c = c[(c.selection == "greedyA") & (c.inference == "ppca") & c.matrix.isin(["block60", "block40", "eng_v2", "helm_mmlu"])]
MC = {"block60": COL["blue"], "block40": COL["blue"], "eng_v2": COL["blue"], "helm_mmlu": COL["orange"], }
MN = {"block60": "MTEB", "helm_mmlu": "HELM"}
MK = {"block60": "o", "block40": "o", "eng_v2": "o", "helm_mmlu": "s"}
rows = []   # (group, label, matrix, axis, level, summary)
def add(group, axis, spec):
    for m, lev, lab in spec:
        if ((c.condition_axis == axis) & (c.matrix == m) & (c.level == lev)).any():
            rows.append((group, lab, m, axis, lev, None))
add("split", "split", [("helm_mmlu", "random_lomo", "random LOMO"), ("helm_mmlu", "family", "leave-family-out"),
                       ("block60", "random_lomo", "random LOMO"), ("block60", "org", "leave-org-out"),
                       ("block60", "family", "leave-family-out"), ("block60", "temporal", "temporal")])
add("history missing (family split)", "overlap", [("helm_mmlu", "random_0.3", "30% random"), ("helm_mmlu", "random_0.5", "50% random"),
                                   ("helm_mmlu", "random_0.7", "70% random"), ("helm_mmlu", "score_0.5", "50% score-dep."),
                                   ("block60", "random_0.5", "50% random"), ("block60", "score_0.5", "50% score-dep.")])
add("task set (MTEB, family split)", "granularity", [("block40", "random20_all_columns", "block40 (40 tasks)"),
                                                     ("block60", "random20_all_columns", "block60 (60 tasks)"),
                                                     ("eng_v2", "random20_all_columns", "MTEB(eng,v2) (41 tasks)")])
for m, lab in (("block60", "MTEB"), ("helm_mmlu", "HELM")):
    if ((c.condition_axis == "granularity") & (c.matrix == m) & c.level.str.startswith("category:")).any():
        rows.append(("held-out category (family split)", f"{lab}: one dot per category", m, "granularity", "category", "cat"))
fig = plt.figure(figsize=(style.WIDTH_IN, 4.0))
gs = GridSpec(1, 2, wspace=.06, left=.27, right=.99, top=.93, bottom=.105, figure=fig)
axf = [fig.add_subplot(gs[0, 0])]
axf.append(fig.add_subplot(gs[0, 1], sharey=axf[0]))
ypos, y, prev = [], 0, None
for g, *_ in rows:
    if prev is not None and g != prev:
        y += 1.3
    ypos.append(y); y += 1; prev = g
for ax, k in zip(axf, (5, 10)):
    for (g, lab, m, ax_, lev, summ), yy in zip(rows, ypos):
        if summ == "cat":
            d = c[(c.condition_axis == ax_) & (c.matrix == m) & c.level.str.startswith("category:") & (c.k == k)]
            v = d.err_mean / d.floor_hist
            ax.plot([v.min(), v.max()], [yy, yy], "-", color=MC[m], lw=.6, alpha=.6)
            ax.plot(v, [yy] * len(v), MK[m], color=MC[m], ms=3, mec="white", mew=.3, alpha=.9, zorder=3)
            continue
        r = c[(c.condition_axis == ax_) & (c.matrix == m) & (c.level == lev) & (c.k == k)].iloc[0]
        f = r.floor_hist
        ax.plot([r.ci_lo / f, r.ci_hi / f], [yy, yy], "-", color=MC[m], lw=1.1)
        ax.plot([r.err_mean / f], [yy], MK[m], color=MC[m], ms=3.6, mec="white", mew=.4, zorder=3)
    ax.axvline(1, color=INK, lw=.6)
    ax.set_xscale("log")
    ax.set_xticks([1, 2, 5, 10, 20]); ax.set_xticklabels(["1", "2", "5", "10", "20"])
    ax.set_title(f"$k={k}$"); ax.set_xlabel(r"error $/\ F$")
    ax.set_ylim(max(ypos) + .8, -1.0)
axf[0].set_yticks(ypos); axf[0].set_yticklabels([r[1] for r in rows])
plt.setp(axf[1].get_yticklabels(), visible=False)
axf[1].tick_params(axis="y", length=0)
# group headers, in the gap above each group
gy = {}
for (g, *_), yy in zip(rows, ypos):
    gy.setdefault(g, []).append(yy)
for g, v in gy.items():
    # x in figure coordinates (left margin), y in data coordinates: the header clears the axis line at 1
    axf[0].text(0.012, min(v) - 0.95, g, transform=mpl.transforms.blended_transform_factory(fig.transFigure, axf[0].transData),
                ha="left", va="center",
                color="#444444", style="italic", fontsize=style.MIN_PT)
for m in ("block60", "helm_mmlu"):
    axf[1].plot([], [], MK[m] + "-", color=MC[m], ms=3.6, label=MN[m])
axf[1].legend(frameon=False, loc="upper right", borderaxespad=0.1, handlelength=1.6)
common.stamp(fig, prelim)
os.makedirs(a.outdir, exist_ok=True)
fig.savefig(os.path.join(a.outdir, "fig5_conditions.pdf"))
common.provenance(a.results, a.outdir, "fig5_conditions", ["conditions.csv", "coverage.csv"])

# Fig A3: coverage
fig = plt.figure(figsize=(style.WIDTH_IN, 2.0))
axc = fig.add_subplot(111)
cv = cov[(cov.selection == "greedyA") & (cov.target_set == "random20")]
for (m, sp, lab, ls) in [("block60", "family", "MTEB, family", "-"), ("block60", "temporal", "MTEB, temporal", "--"),
                         ("helm_mmlu", "family", "HELM, family", "-"), ("helm_mmlu", "random_lomo", "HELM, random LOMO", "--")]:
    r = cv[(cv.matrix == m) & (cv.split == sp)].sort_values("k")
    if r.empty:
        continue
    axc.fill_between(r.k, r.ci_lo, r.ci_hi, color=MC[m], alpha=.15, lw=0)
    axc.plot(r.k, r.empirical_coverage, ls, color=MC[m], label=lab)
axc.axhline(0.9, color=INK, lw=.6)
axc.set_xscale("log"); axc.set_xticks([1, 3, 10, 30]); axc.set_xticklabels(["1", "3", "10", "30"])
axc.set_xlabel(r"benchmarks run, $k$"); axc.set_ylabel("coverage of 90% interval")
axc.set_ylim(.6, 1)
axc.legend(frameon=False, ncol=2, loc="lower right", fontsize=style.MIN_PT)
common.stamp(fig, prelim)
os.makedirs(a.outdir, exist_ok=True)
fig.savefig(os.path.join(a.outdir, "figA3_coverage.pdf"))
common.provenance(a.results, a.outdir, "figA3_coverage", ["coverage.csv"])

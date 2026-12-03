"""Fig 3 (C1, real matrices): realized E(k)/F vs the pre-run predicted curve, family-held-out.

Reads results/curve.csv (realized), results/law_pred.csv (prediction from the history only,
exact P_S averaged over random S, or for the greedy-A set) and results/kstar.csv (k*_eps, F_hist floor).
Main: two panels side by side (MTEB block60 | HELM-MMLU), per-benchmark targets, y = E/F - 1 (relative excess over the floor);
dotted lines: eps = 5, 10, 20%. Triangle = predicted k*; an open triangle at the right edge = realized error never reached
(1+eps)F (the share of bootstrap resamples without a crossing is in Tab 2). The number at the end of the realized greedy-A
curve is E(kmax)/F_hist. The four-term attribution that used to sit beside it is Fig A4 (figA4_fourterm.py); the history-fit
CV panel was dropped from the figure (its numbers are in the appendix tables).
`--panels aggregate` draws the mean-over-targets E(k) panels instead (appendix Fig A2).
"""
import os, sys
import numpy as np
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style, common
from style import COL, INK

a = common.parse(__doc__)
style.apply()
cur = common.done_rows(common.load(a.results, "curve.csv"))
law = common.done_rows(common.load(a.results, "law_pred.csv"))
ks = common.done_rows(common.load(a.results, "kstar.csv"))
prelim = common.require_final(a.results, ["curve.csv", "law_pred.csv", "kstar.csv"], a.preliminary)
if "target_set" not in law:
    raise SystemExit("law_pred.csv has no target_set column (experiment-repo#3): cannot pick the random20 rows")
SPLIT, TS = "family", "random20"
cur = cur[(cur.split == SPLIT) & (cur.target_set == TS) & (cur.units == "z") & (cur.inference == "ppca")]
law = law[(law.split == SPLIT) & (law.target_set == TS)]
ks = ks[(ks.split == SPLIT) & (ks.target_set == TS) & (ks.floor_type == "F_hist") & (ks.inference == "ppca")]
matrices = [m for m in ["block60", "helm_mmlu"] if m in set(cur.matrix)]
if a.matrix:
    matrices = [a.matrix]
SEL = {"greedyA": ("greedy A-opt.", COL["blue"], "E_pred_exact_greedyA"),
       "random": ("random", COL["grey"], "E_pred_exact_random")}
AGG = a.panels == "aggregate"
ML = {"block60": "MTEB block60", "helm_mmlu": "HELM-MMLU"}
metrics = [("aggregate", "mean over targets")] if AGG else [("per_bench", "per-benchmark targets")]
if AGG:
    fig, axs = plt.subplots(len(matrices), 1, figsize=(style.WIDTH_IN * .5, 2.15 * len(matrices) + .45), squeeze=False)
else:
    fig, axs = plt.subplots(1, len(matrices), figsize=(style.WIDTH_IN, 2.3), squeeze=False, sharey=True)
for i, m in enumerate(matrices):
    for j, (met, title) in enumerate(metrics):
        ax = axs[i, j] if AGG else axs[0, i]
        l = law[(law.matrix == m) & (law.metric == met)].sort_values("k")
        F = float(l.F.iloc[0])
        for s, (lab, c, pcol) in SEL.items():
            r = cur[(cur.matrix == m) & (cur.metric == met) & (cur.selection == s)].sort_values("k")
            ax.fill_between(r.k, np.clip(r.ci_lo / F - 1, 1e-3, None), r.ci_hi / F - 1, color=c, alpha=.18, lw=0)
            ax.plot(r.k, r.err_mean / F - 1, "-", color=c, label=f"realized, {lab}")
            ax.plot(l.k, l[pcol] / F - 1, "--", color=c if s != "random" else INK, lw=1,
                    label=f"predicted, {lab}")
        for e in (0.05, 0.10, 0.20):
            ax.axhline(e, color=COL["grey"], lw=.5, ls=":")
        kk = ks[(ks.matrix == m) & (ks.metric == met) & (ks.selection == "greedyA")]
        kmax = cur[cur.matrix == m].k.max()
        for _, row in kk.iterrows():
            y = row.eps
            if np.isfinite(row.kstar_pred):
                ax.plot([row.kstar_pred], [y], "v", ms=4.5, color=COL["blue"], mec="white", mew=.5, zorder=5)
            if row.status == "ok":
                ax.plot([row.kstar_real], [y], "o", ms=4, color=COL["blue"], mec="white", mew=.5, zorder=5)
            else:
                ax.plot([kmax], [y], ">", ms=4.5, mfc="white", mec=COL["blue"], mew=.9, clip_on=False, zorder=5)
        if len(kk):
            r0 = kk.iloc[0]
            ax.annotate(rf"${r0.err_at_kmax / r0.floor:.2f}\,F$", (kmax, r0.err_at_kmax / r0.floor - 1), xytext=(-2, 6),
                        textcoords="offset points", ha="right", va="bottom", fontsize=style.MIN_PT, color=COL["blue"],
                        bbox=dict(fc="white", ec="none", alpha=.85, pad=.6))
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_yticks([.05, .1, .2, .5, 1, 2, 5, 10]); ax.set_yticklabels(["5%", "10%", "20%", "50%", "100%", "200%", "500%", "1000%"])
        ax.set_ylim(0.03, None)
        ax.set_xlabel(r"benchmarks run, $k$")
        if (j == 0 and AGG) or (not AGG and i == 0):
            ax.set_ylabel(r"excess $E/F-1$" if not AGG else f"{m}\n" + r"excess $E/F-1$")
        if AGG:
            if i == 0:
                ax.set_title(title)
        else:
            ax.set_title(f"{ML[m]}, per-benchmark", loc="left")
common.stamp(fig, prelim)
if AGG:
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, frameon=False, columnspacing=1.0, handlelength=1.8)
    fig.tight_layout(rect=(0, .12, 1, 1))
else:
    fig.subplots_adjust(left=.095, right=.995, top=.93, bottom=.35, wspace=.08)
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", bbox_to_anchor=(.5, 0.0), ncol=2, frameon=False, handlelength=2.2, labelspacing=.25,
               columnspacing=2.0, borderaxespad=.2, borderpad=0)
os.makedirs(a.outdir, exist_ok=True)
fig.savefig(os.path.join(a.outdir, "figA2_law_real_aggregate.pdf" if AGG else "fig3_law_real.pdf"))
common.provenance(a.results, a.outdir, "figA2_law_real_aggregate" if AGG else "fig3_law_real",
                  ["curve.csv", "law_pred.csv", "kstar.csv"])

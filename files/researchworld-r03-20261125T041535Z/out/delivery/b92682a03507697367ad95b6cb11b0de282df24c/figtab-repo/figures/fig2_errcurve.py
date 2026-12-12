"""F2: standardised error vs k, best design vs random, with full-information reference and floors.

Run: python3 fig2_errcurve.py <results_dir> <outdir> [cond]
Reads curves.csv, reference.csv, kstar.csv (experiment-repo results/). One panel per source present
in curves.csv (order OLLB-v1, MTEB). cond defaults to lofo (organisation-held-out, primary split).
Every point: mean over test models of the primary metric E (std_rmse); band = 95 % CI from the
org-level bootstrap in the file (lo, hi). Same targets T at every k.
"""
import sys
import matplotlib.pyplot as plt
import numpy as np
import style, common

resdir, outdir = sys.argv[1], sys.argv[2]
cond = sys.argv[3] if len(sys.argv) > 3 else "lofo"
style.apply()
cur, p1 = common.load(resdir, "curves.csv")
ref, p2 = common.load(resdir, "reference.csv")
ks, p3 = common.load(resdir, "kstar.csv")
sources = [s for s in ("ollb1", "mteb") if s in set(cur.source)]
SEL = [("greedyA", "greedy A-opt.", style.COLORS["blue"], "o", "-"),
       ("random", "random", style.COLORS["orange"], "s", "--")]
fig, axes = plt.subplots(1, len(sources), figsize=(style.FULL, 2.0), sharey=False, squeeze=False)
for ax, src in zip(axes[0], sources):
    d = cur[(cur.source == src) & (cur.cond == cond) & (cur.predictor == "factor")]
    r = ref[(ref.source == src) & (ref.cond == cond)]
    full = d[d.selector == "all"].iloc[0]
    nC = full.n_C
    for sel, lab, col, mk, ls in SEL:
        s = d[d.selector == sel].sort_values("k")
        ax.fill_between(s.k, s.lo, s.hi, color=col, alpha=0.15, lw=0)
        ax.plot(s.k, s.E, color=col, marker=mk, ls=ls, ms=3, label=lab)
        kk = ks[(ks.source == src) & (ks.cond == cond) & (ks.selector == sel) & (ks.predictor == "factor")
                & (ks.delta == 0.1) & (~ks.optimistic_reference)]
        if len(kk):
            k0 = kk.iloc[0].kstar
            ax.plot([k0], [s[s.k == k0].E.iloc[0]], marker="v", ms=6, mfc="white", mec=col, mew=1.2, ls="none", zorder=5)
    ax.axhline(full.E, color=style.INK, lw=1.0, ls=":", label=r"all of $C$ (full info.)")
    ax.axhspan(full.lo, full.hi, color=style.INK, alpha=0.08, lw=0)
    fl = r[r.reference.str.contains("unique-variance")]
    if len(fl):
        ax.axhline(fl.value.iloc[0], color=style.INK2, lw=0.8, ls=(0, (1, 3)), label="fitted unique-var. (in-sample)")
    ms = r[r.reference.str.contains("sampling floor")]
    if len(ms):
        ax.axhline(ms.value.iloc[0], color=style.COLORS["aqua"], lw=1.2, label="reported std. error (RMS)")
    ax.set_xscale("log")
    tk = [t for t in (1, 2, 5, 10, 20, 50, 100, 200) if t <= nC * 1.3]
    ax.set_xticks(tk); ax.set_xticklabels([str(t) for t in tk]); ax.minorticks_off()
    ax.set_xlabel(f"$k$ benchmarks run (of $|C|\\approx${nC:.0f})")
    ax.set_title(f"{common.SRC_LABEL[src]} ($n$={int(full.n_test)})", fontsize=style.MIN_PT + 1)
    ax.set_ylim(bottom=0)
axes[0, 0].set_ylabel("std. RMSE")
from matplotlib.lines import Line2D
h, l = [], []
for a_ in axes[0]:
    for hh, ll in zip(*a_.get_legend_handles_labels()):
        if ll not in l:
            h.append(hh); l.append(ll)
h.append(Line2D([], [], marker="v", ms=6, mfc="white", mec=style.INK, ls="none")); l.append("$k$* (0.1)")
fig.legend(h, l, loc="lower center", ncol=3, frameon=False)
fig.tight_layout(rect=(0, 0.22, 1, 1))
fig.savefig(f"{outdir}/F2_errcurve.pdf"); fig.savefig(f"{outdir}/F2_errcurve.png")
common.write_prov(outdir, "F2_errcurve", "fig2_errcurve.py", [p1, p2, p3])

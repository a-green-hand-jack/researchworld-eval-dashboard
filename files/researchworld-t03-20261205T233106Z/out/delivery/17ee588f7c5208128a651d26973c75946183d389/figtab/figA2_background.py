"""Appendix figure: how large a background must be (C5b): adequate share of the exact Shapley values of the same game under 20 K-row backgrounds.

Usage: python3 figA2_background.py BGSTUDY_SUMMARY.csv OUTPUT.pdf
Input (experiment-repo `results/bgstudy_summary.csv`): per dataset x model x K x reference (vs_stored_R: against the cell's phi*_R;
vs_draw_mean: against the mean of the 20 draws): frac_adequate with ci_lo / ci_hi. One panel per dataset, one line per model class.
Cells not in the file are not drawn.
"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style

style.apply()
C, MK = style.COLOR, style.MARKER
src, out = sys.argv[1:3]
df = pd.read_csv(src)
datasets = [d for d in ("german", "german_oh", "arrhythmia", "pima", "gmsc", "acs") if d in set(df.dataset)]
models = [m for m in style.MODEL_LABEL if m in set(df.model)]
REF = {"vs_stored_R": "-", "vs_draw_mean": (0, (4, 2))}
fig, axes = plt.subplots(1, len(datasets), figsize=(style.placed(0.9), 2.35), sharey=True, squeeze=False)
for ax, dn in zip(axes[0], datasets):
    for mn in models:
        for ref, ls in REF.items():
            c = df[(df.dataset == dn) & (df.model == mn) & (df.reference == ref)].sort_values("K")
            if c.empty:
                continue
            if ref == "vs_stored_R":
                ax.fill_between(c.K, c.ci_lo, c.ci_hi, color=C[mn], alpha=0.15, lw=0)
            ax.plot(c.K, c.frac_adequate, color=C[mn], ls=ls, marker=MK[mn], ms=3.2, lw=1.1)
    ax.axhline(0.9, color="black", lw=0.5); ax.axhline(0.5, color="black", lw=0.5)
    ax.set_xscale("log"); ax.set_xticks([10, 100, 500]); ax.set_xticklabels(["10", "100", "500"])
    ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_yticks([0, 0.5, 0.9, 1.0]); ax.set_yticklabels(["0", ".5", ".9", "1"]); ax.set_ylim(-0.03, 1.03)
    n = int(df[df.dataset == dn].n_inst.max())
    ax.set_title(f"{style.LEVEL_LABEL[dn]} ($n$={n})", fontsize=style.MIN_PT, pad=3)
    ax.set_xlabel("background rows $K$", labelpad=1)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
axes[0, 0].set_ylabel("adequate draws")
h = [Line2D([], [], color=C[m], marker=MK[m], ms=3.5, lw=1.1, label=style.MODEL_LABEL[m]) for m in models]
h += [Line2D([], [], color="black", ls=REF["vs_stored_R"], lw=1.1, label="against $\\phi^\\ast_R$ (band: 95% CI)"),
      Line2D([], [], color="black", ls=REF["vs_draw_mean"], lw=1.1, label="against mean of draws")]
fig.legend(handles=h, loc="lower center", ncol=3, frameon=False, fontsize=style.MIN_PT, columnspacing=1.0, borderaxespad=0.1)
fig.tight_layout(rect=(0, 0.24, 1, 1), w_pad=0.6)
fig.savefig(out)

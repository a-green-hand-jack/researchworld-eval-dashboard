"""Fig 2: adequate-instance fraction vs budget B, one panel per dataset (the verdict map).

Usage: python3 fig2_map.py CELL_SUMMARY.csv OUTPUT.pdf [PROTOCOL=F]
Built at the placed width: full \\linewidth for F (Fig 2), 0.9 \\linewidth for R (appendix Fig A3).
Input: experiment-repo `results/cell_summary.csv` (one row per dataset x model x explainer x protocol x budget).
Columns used: dataset, model, explainer, protocol, rows_B, is_default, exact_by_construction, complete, n_inst,
frac_adequate, ci_lo, ci_hi. Optional columns, drawn only if present: null_global_frac_adequate (global-ranking null,
budget independent, per cell), eqcost2_frac_adequate (two runs at B/2 averaged, drawn only where the grid has B/2),
tail10_mean_p (mean adequacy probability of the worst 10% of instances, drawn at the library default).
Rows with complete = 0 and cells absent from the file are not drawn (never filled).
"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style

style.apply()
C, MK = style.COLOR, style.MARKER
src, out = sys.argv[1], sys.argv[2]
proto = sys.argv[3] if len(sys.argv) > 3 else "F"
df = pd.read_csv(src)
df = df[(df.protocol == proto) & (df.complete == 1)]
# top row: the settings where the library default is stochastic (d > 11); bottom row: those where it enumerates (exact)
ORDER = ["german", "german_oh", "arrhythmia", "pima", "gmsc", "acs"]
datasets = [d for d in ORDER if d in set(df.dataset)]
models = [m for m in style.MODEL_LABEL if m in set(df.model)]
explainers = [e for e in style.EXPLAINER_LS if e in set(df.explainer)]
ncol = 3
nrow = int(np.ceil(len(datasets) / ncol))
fig, axes = plt.subplots(nrow, ncol, figsize=(style.TEXT_WIDTH_IN if proto == "F" else style.placed(0.9), 1.75 * nrow + 0.95),
                         sharey=True, squeeze=False)
for ax, dn in zip(axes.ravel(), datasets):
    sub = df[df.dataset == dn]
    for mn in models:
        for ex in explainers:
            c = sub[(sub.model == mn) & (sub.explainer == ex)].sort_values("rows_B")
            if c.empty:
                continue
            ax.fill_between(c.rows_B, c.ci_lo, c.ci_hi, color=C[mn], alpha=0.15, lw=0)
            ax.plot(c.rows_B, c.frac_adequate, color=C[mn], ls=style.EXPLAINER_LS[ex],
                    marker=MK[mn], ms=3.2, lw=1.1)
            d = c[c.is_default == 1]
            ax.plot(d.rows_B, d.frac_adequate, ls="none", marker="o", ms=7, mfc="none",
                    mec="black", mew=0.9)
            e = d[d.exact_by_construction == 1]
            ax.plot(e.rows_B, e.frac_adequate, ls="none", marker=".", ms=3, color="black")
            if ex == "shap_default":
                if "eqcost2_frac_adequate" in c:
                    q = c.dropna(subset=["eqcost2_frac_adequate"])
                    ax.plot(q.rows_B, q.eqcost2_frac_adequate, ls="none", marker="x", ms=4,
                            mew=1.0, color=C[mn])
                if "null_global_frac_adequate" in c and c.null_global_frac_adequate.notna().any():
                    ax.axhline(c.null_global_frac_adequate.iloc[0], color=C[mn], lw=0.8, ls=":")
                if "tail10_mean_p" in c:
                    t = d.dropna(subset=["tail10_mean_p"])
                    ax.plot(t.rows_B, t.tail10_mean_p, ls="none", marker="v", ms=4, mfc="white",
                            mec=C[mn], mew=0.9)
    ax.axhline(0.9, color="black", lw=0.5); ax.axhline(0.5, color="black", lw=0.5)
    ax.set_yticks([0, 0.5, 0.9, 1.0]); ax.set_yticklabels(["0", ".5", ".9", "1"])
    ax.set_xscale("log"); ax.set_ylim(-0.03, 1.03)
    ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v / 1000:g}k"))   # 10k, 100k: no 10^k exponents (they print at 5.6 pt)
    lo_b, hi_b = sub.rows_B.min(), sub.rows_B.max()
    if sum(lo_b * 0.8 <= 10.0 ** k <= hi_b * 1.2 for k in range(2, 8)) < 2:  # narrow range: label 1-2-5 ticks in k rows
        t = [v * 10 ** k for k in range(3, 7) for v in (1, 2, 5) if lo_b * 0.8 <= v * 10 ** k <= hi_b * 1.2]
        ax.set_xticks(t); ax.set_xticklabels([f"{v / 1000:g}k" for v in t])
    lo, hi = int(sub.n_inst.min()), int(sub.n_inst.max())
    ax.set_title(f"{style.LEVEL_LABEL[dn]} ($n$={lo if lo == hi else f'{lo}-{hi}'})", fontsize=style.MIN_PT, pad=3)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
for ax in axes.ravel()[len(datasets):]:
    ax.axis("off")
for ax in axes[:, 0]:
    ax.set_ylabel("adequate instances")
for ax in axes[-1]:
    ax.set_xlabel("budget $B$ (rows to predict)")
handles = [Line2D([], [], color=C[m], marker=MK[m], ms=3.5, lw=1.1, label=style.MODEL_LABEL[m]) for m in models]
handles += [Line2D([], [], color="black", ls=style.EXPLAINER_LS[e], lw=1.1, label=e) for e in explainers]
handles += [Line2D([], [], ls="none", marker="o", ms=7, mfc="none", mec="black", label="library default"),
            Line2D([], [], ls="none", marker="$\\odot$", ms=7, color="black", label="default, exact"),
            Line2D([], [], color=C["grey"], ls=":", lw=1.0, label="global-ranking null")]
shown = lambda col: col in df and df[col].notna().any()   # legend only what the file lets this protocol draw
if shown("eqcost2_frac_adequate"):
    handles += [Line2D([], [], ls="none", marker="x", ms=4, mew=1.0, color=C["grey"], label="2 runs at $B$/2")]
if shown("tail10_mean_p"):
    handles += [Line2D([], [], ls="none", marker="v", ms=4, mfc="white", mec=C["grey"], label="worst 10%")]
fig.legend(handles=handles, loc="lower center", ncol=5, frameon=False, fontsize=style.MIN_PT,
           handlelength=2.2, columnspacing=1.0, borderaxespad=0.1)
fig.tight_layout(rect=(0, 0.17, 1, 1), h_pad=0.6, w_pad=0.6)
fig.savefig(out)

"""F3: budget x dimension map of the pre-set verdict ("sufficient" / "depends" / "insufficient") per explainer.

Reads results/cells_<dataset>.csv (column `verdict`: sufficient if frac_pass >= 0.95, insufficient if < 0.80, else depends;
frac_pass = share of non-tied instances passing both pre-set criteria). One panel per explainer; rows = (dataset, model)
ordered by d, columns = budget m (distinct coalitions); blank = budget not run for that dataset.
Usage: python f3_phase_map.py RESULTS_DIR OUTFILE
"""
import sys, glob, os
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import style as S

res, outfile = sys.argv[1], sys.argv[2]
S.apply()
cells = pd.concat([pd.read_csv(p) for p in sorted(glob.glob(f"{res}/cells_*.csv"))])
cells = cells[cells.dataset.isin(S.E1_DATASETS)]
NAMES = {"pima": "Pima", "acs_income": "ACS-Inc.", "acs_employment": "ACS-Emp.", "german": "German"}
dss = sorted(cells.dataset.unique(), key=lambda d: cells[cells.dataset == d].d.iloc[0])
models = ["lr", "rf", "xgb", "mlp"]
budgets = sorted(cells.budget.unique())
LEVEL = {"insufficient": 0, "depends": 1, "sufficient": 2}
COL = ["#cfccc4", "#8fb4e3", "#1d4f91"]
order = ["kernel", "permutation", "leverage", "mc", "kernel_unbiased"]
rows = [(d, m) for d in dss for m in models]
ypos = {}
y = 0
for d in dss:
    for m in models:
        ypos[(d, m)] = y; y += 1
    y += 0.6
H = y - 0.6

fig, axes = plt.subplots(2, 3, figsize=(S.W - 0.1, 0.17 * H * 2 + 1.1))
for ax, e in zip(axes.flat, order):
    st = S.EXPLAINER["unbiased_kernel" if e == "kernel_unbiased" else e]
    q = cells[cells.explainer == e]
    for (d, m), yy in ypos.items():
        for bi, b in enumerate(budgets):
            r = q[(q.dataset == d) & (q.model == m) & (q.budget == b)]
            if r.empty:
                continue
            ax.add_patch(plt.Rectangle((bi - 0.5, yy - 0.5), 1, 1, fc=COL[LEVEL[r.verdict.iloc[0]]], ec="white", lw=0.5))
    ax.set_xlim(-0.5, len(budgets) - 0.5); ax.set_ylim(H - 0.5 + 0.0, -0.5)
    ax.set_xticks(range(len(budgets)))
    ax.set_xticklabels([str(b) if (i % 2 == 0) else "" for i, b in enumerate(budgets)])
    ax.set_yticks([yy for yy in ypos.values()]); ax.set_yticklabels([S.MODEL[m]["label"] for (_, m) in ypos], fontsize=7)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    ax.set_title(st["label"], fontsize=8)
    for d in dss[1:]:
        pass
    ax.set_xlabel("budget $m$")
for ax in axes.flat[len(order):]:
    ax.axis("off")
# dataset labels on the left-most panels
for ax in axes[:, 0]:
    for d in dss:
        yc = np.mean([ypos[(d, m)] for m in models])
        ax.annotate(f"{NAMES[d]}\n$d$={int(cells[cells.dataset == d].d.iloc[0])}", xy=(-0.55, yc), xycoords=("axes fraction", "data"),
                    ha="right", va="center", fontsize=7, rotation=90, color=S.INK2)
for ax in axes.flat[1:len(order)]:
    ax.set_yticklabels([]) if ax in axes[:, 1:].flat else None
leg = [Patch(fc=COL[2], label="sufficient ($\\geq$95% pass)"), Patch(fc=COL[1], label="depends"), Patch(fc=COL[0], ec=S.GRID, label="insufficient ($<$80%)")]
axes[1, 2].legend(handles=leg, loc="center", fontsize=7.5, title="verdict", title_fontsize=7.5, handlelength=1.2)
axes[1, 2].set_visible(True)
fig.text(0.5, -0.005, "cell = (dataset, model, estimator, budget); blank = not run.\n$R$=30 runs, exact reference; thresholds on the share of instances passing both criteria",
         ha="center", va="top", fontsize=7, color=S.INK2)
fig.tight_layout(rect=(0.02, 0.03, 1, 1), w_pad=0.2, h_pad=0.6)
S.check_min_font(fig)
S.save_checked(fig, outfile)

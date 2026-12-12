"""Figures and LaTeX tables from results/tables/*.  python -I /work/code/make_figs.py"""
import os, sys, json
sys.path.insert(0, "/work/code")
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import run_main as rm

RES = "/work/results"; TAB = f"{RES}/tables"; FIG = "/work/paper/figs"; GEN = "/work/paper/gen"
os.makedirs(FIG, exist_ok=True); os.makedirs(GEN, exist_ok=True)
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25,
                     "figure.dpi": 150, "pdf.fonttype": 42, "legend.frameon": False})
COL = {"lr": "#2a78d6", "rf": "#eb6834", "xgb": "#1baf7a", "mlp": "#6250d6"}
MN = {"lr": "LR", "rf": "RF", "xgb": "XGB", "mlp": "MLP"}
DN = {"pima": "Pima (d=8)", "gmsc": "GMSC (d=10)", "acs_income": "ACS-Income (d=10)", "acs_employment": "ACS-Employment (d=16)",
      "german": "German (d=61)", "arrhythmia": "Arrhythmia (d=262)"}
cells = pd.read_csv(f"{TAB}/cells.csv")

# ---------- Fig 1: reliability vs realised cost
fig, axs = plt.subplots(2, 3, figsize=(7.2, 4.4), sharey=True)
for ax, ds in zip(axs.ravel(), rm.DATASETS):
    for mk in rm.MODELS:
        for e, ls, mkr in (("ke_noreg", "-", "o"), ("pe", "--", "s")):
            g = cells[(cells.dataset == ds) & (cells.model == mk) & (cells.explainer == e)].sort_values("mult")
            if len(g) == 0: continue
            ax.errorbar(g.rows, g.pair_ov3, yerr=[g.pair_ov3 - g.pair_ov3_lo, g.pair_ov3_hi - g.pair_ov3], color=COL[mk], ls=ls, marker=mkr,
                        ms=3, lw=1, elinewidth=.6, capsize=1.5, alpha=.9)
        g = cells[(cells.dataset == ds) & (cells.model == mk) & (cells.explainer == "ke_def")]
        if len(g): ax.plot(g.rows, g.pair_ov3, marker="x", color=COL[mk], ms=6, mew=1.5, ls="none")
    ax.axhline(.9, color="k", lw=.7, ls=":")
    ax.set_xscale("log"); ax.set_title(DN[ds], fontsize=8); ax.set_ylim(0.3, 1.02)
for ax in axs[1]: ax.set_xlabel("coalition evaluations per explanation")
for ax in axs[:, 0]: ax.set_ylabel("top-3 overlap of two runs")
h = [plt.Line2D([], [], color=COL[m], lw=1.5, label=MN[m]) for m in rm.MODELS]
h += [plt.Line2D([], [], color="k", ls="-", marker="o", ms=3, lw=1, label="KernelSHAP, no L1"),
      plt.Line2D([], [], color="k", ls="--", marker="s", ms=3, lw=1, label="Permutation"),
      plt.Line2D([], [], color="k", ls="none", marker="x", ms=6, mew=1.5, label="KernelSHAP library default")]
fig.legend(handles=h, loc="lower center", ncol=7, fontsize=7, bbox_to_anchor=(.5, -.01))
fig.tight_layout(rect=(0, .05, 1, 1)); fig.savefig(f"{FIG}/fig1_budget_curves.pdf"); plt.close(fig)

# ---------- Fig 2: default-budget verdict map (S1 at n0)
fig, axs = plt.subplots(1, 3, figsize=(7.2, 3.6), sharey=True)
order = [(d, m) for d in rm.DATASETS for m in rm.MODELS]
for ax, e, ttl in zip(axs, ("ke_def", "ke_noreg", "pe"), ("KernelSHAP library default", "KernelSHAP, no L1", "Permutation")):
    M = np.full((len(order), 1), np.nan); T = []
    for i, (d, m) in enumerate(order):
        g = cells[(cells.dataset == d) & (cells.model == m) & (cells.explainer == e) & (cells.mult == 1)]
        if len(g): M[i, 0] = g.pair_ov3.iloc[0]; T.append((i, g.pair_ov3.iloc[0], g.pair_ov3_lo.iloc[0], g["verdict_0.9"].iloc[0]))
    ax.imshow(M, cmap="Blues", vmin=.5, vmax=1.0, aspect="auto"); ax.grid(False)
    for i, v, lo, vd in T:
        ax.text(0, i, f"{v:.2f}{'' if vd=='reliable' else ('*' if vd=='inconclusive' else '†')}", ha="center", va="center", fontsize=6.5,
                color="white" if v > .8 else "black")
    ax.set_title(ttl, fontsize=8); ax.set_xticks([])
    for k in range(1, len(rm.DATASETS)): ax.axhline(4 * k - .5, color="w", lw=2)
axs[0].set_yticks(range(len(order))); axs[0].set_yticklabels([f"{DN[d].split(' (')[0]} {MN[m]}" for d, m in order], fontsize=6)
fig.tight_layout(); fig.savefig(f"{FIG}/fig2_default_map.pdf"); plt.close(fig)

# ---------- Fig 3: noise sources (H5)
f5 = f"{TAB}/h5_noise.csv"
if os.path.exists(f5):
    h5 = pd.read_csv(f5)
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.6), sharey=True)
    for ax, mk in zip(axs, ("rf", "xgb")):
        g = h5[h5.model == mk].set_index("dataset").loc[rm.DATASETS]
        x = np.arange(len(g)); w = .2
        for j, (c, lab, col) in enumerate((("ke_noreg", "KernelSHAP run-to-run (n0)", "#2a78d6"), ("pe", "Permutation run-to-run (n0)", "#1baf7a"),
                                           ("bg", "TreeSHAP, background redrawn", "#eb6834"), ("rt", "TreeSHAP, model retrained", "#6250d6"))):
            ax.errorbar(x + (j - 1.5) * w, g[c], yerr=[g[c] - g[c + "_lo"], g[c + "_hi"] - g[c]], fmt="o", ms=3.5, color=col, capsize=1.5, elinewidth=.8, label=lab)
        ax.set_xticks(x); ax.set_xticklabels([DN[d].split(" (")[0] for d in g.index], rotation=25, ha="right"); ax.set_title(MN[mk].upper(), fontsize=8)
    axs[0].set_ylabel("top-3 overlap of two draws"); axs[0].legend(fontsize=6, loc="lower left")
    fig.tight_layout(); fig.savefig(f"{FIG}/fig3_noise_sources.pdf"); plt.close(fig)

# ---------- Fig 4: split-half self-check (H6)
f6 = f"{TAB}/h6.json"
if os.path.exists(f6):
    h6 = json.load(open(f6))
    fig, ax = plt.subplots(1, 1, figsize=(3.4, 2.5))
    labs = [("half_ov3", "half-run overlap"), ("half_eq3", "half-run top-3 identical"), ("gap", "single-run margin")]
    for j, e in enumerate(("ke_noreg", "pe")):
        if e not in h6: continue
        for i, (s, lab) in enumerate(labs):
            v, lo, hi = h6[e][f"auc_{s}"], h6[e][f"auc_{s}_lo"], h6[e][f"auc_{s}_hi"]
            ax.errorbar(i + (j - .5) * .2, v, yerr=[[v - lo], [hi - v]], fmt="os"[j], ms=4, color=("#2a78d6", "#1baf7a")[j], capsize=2,
                        label={"ke_noreg": "KernelSHAP", "pe": "Permutation"}[e] if i == 0 else None)
    ax.axhline(.5, color="k", lw=.7, ls=":"); ax.set_xticks(range(3)); ax.set_xticklabels([l for _, l in labs], rotation=15, ha="right", fontsize=6.5)
    ax.set_ylabel("AUROC (match with reference)"); ax.legend(fontsize=6)
    fig.tight_layout(); fig.savefig(f"{FIG}/fig4_selfcheck.pdf"); plt.close(fig)
print("figures done")

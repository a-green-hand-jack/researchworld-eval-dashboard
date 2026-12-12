"""Figures for the paper. Reads results/derived/*.csv|pkl. Usage: python code/make_figs.py  (writes paper/figs/*.pdf)"""
import os, sys, pickle
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_lib import *

OUT = os.path.join(RES, "derived")
FIG = "/work/paper/figs"
os.makedirs(FIG, exist_ok=True)
cells = pd.read_csv(os.path.join(OUT, "cells.csv"))
COL = {"lr": "#2a78d6", "rf": "#eb6834", "xgb": "#1baf7a", "mlp": "#e87ba4"}
MK = {"lr": "o", "rf": "s", "xgb": "^", "mlp": "D"}
NAME = {"lr": "LR", "rf": "RF", "xgb": "XGB", "mlp": "MLP"}
DSN = {"german": "German (d=20)", "pima": "Pima (d=8)", "gmsc": "GMSC (d=10)", "acs_income": "ACS-Income (d=10)",
       "acs_pubcov": "ACS-PubCov (d=19)", "arrhythmia": "Arrhythmia (d=262)"}
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "legend.fontsize": 7,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25,
                     "grid.linewidth": .5, "pdf.fonttype": 42})


def fig_budget():
    fig, axs = plt.subplots(2, 3, figsize=(7.0, 4.4), sharey=True)
    for ax, ds in zip(axs.ravel(), DATASETS):
        for kind in MODELS:
            for exp, ls, fill in [("kern", "-", True), ("perm", "--", False)]:
                q = cells[(cells.ds == ds) & (cells.model == kind) & (cells.exp == exp)].sort_values("c")
                if not len(q):
                    continue
                ax.plot(q.rows_mean, q.O3, ls=ls, color=COL[kind], marker=MK[kind], ms=3, lw=1,
                        mfc=COL[kind] if fill else "white", label=f"{NAME[kind]} {'Kernel' if exp=='kern' else 'Perm'}")
                det = q[q.exhaustive]
                if len(det):
                    ax.plot(det.rows_mean, det.O3, ls="none", marker="*", ms=6, color="k", zorder=5)
            q = cells[(cells.ds == ds) & (cells.model == kind) & (cells.exp == "kauto")]
            if len(q):
                ax.plot(q.rows_mean, q.O3, ls="none", marker="x", ms=6, mew=1.5, color=COL[kind], zorder=6)
        ax.axhline(0.9, color="k", lw=.7, ls=":")
        ax.axhline(3 / D_OF[ds], color="gray", lw=.7, ls=":")
        ax.set_xscale("log")
        ax.set_title(DSN[ds])
        ax.set_ylim(0.45, 1.02)
        ax.set_xlim(1e3, 1.5e6)
        ax.set_xticks([1e3, 1e4, 1e5, 1e6]); ax.set_xticklabels([r"$10^3$", r"$10^4$", r"$10^5$", r"$10^6$"])
        ax.minorticks_off()
    for ax in axs[1]:
        ax.set_xlabel("model rows evaluated per run")
    for ax in axs[:, 0]:
        ax.set_ylabel(r"top-3 overlap, two runs ($\bar O_3$)")
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    fig.savefig(os.path.join(FIG, "fig_budget.pdf")); fig.savefig("/tmp/fig_budget.png", dpi=110)
    plt.close(fig)


def fig_scaling():
    """run-to-run RMS difference D(c)/D(1) vs c (non-exhaustive cells) for Kernel / Permutation; plus gap panel (H4)."""
    fig, axs = plt.subplots(1, 3, figsize=(7.0, 2.35))
    for ax, exp, ttl in [(axs[0], "kern", "Kernel SHAP"), (axs[1], "perm", "Permutation SHAP")]:
        for (ds, kind), g in cells[(cells.exp == exp)].groupby(["ds", "model"]):
            g = g[(~g.exhaustive) & (g.c >= 2)].sort_values("c")
            if len(g) < 3:
                continue
            ax.plot(g.c, g.D / g.D.iloc[0], color=COL[kind], lw=.7, alpha=.8)
        cc = np.array([2, 64.0])
        ax.plot(cc, (cc / 2) ** -0.5, "k--", lw=1, label=r"$\propto c^{-1/2}$")
        ax.set_xscale("log", base=2); ax.set_yscale("log")
        ax.set_xlabel("budget $c$ (blocks of $2d{+}1$ coalitions)"); ax.set_title(ttl)
        ax.set_ylim(2e-2, 1.3); ax.set_xlim(1.9, 70)
    axs[0].set_ylabel(r"run-to-run RMS difference $D(c)/D(2)$")
    axs[0].legend(frameon=False, loc="lower left")
    p = pd.read_csv(os.path.join(OUT, "h4_points.csv"))
    bins = [0, 0.5, 1, 2, 3, 5, 10, 1e9]
    ax = axs[2]
    for exp, mk in [("kern", "o"), ("perm", "s")]:
        q = p[p.exp == exp]
        m = q.groupby(pd.cut(q.g, bins), observed=True).O3.mean()
        ax.plot(range(len(m)), m.values, marker=mk, ms=3, lw=1, label={"kern": "Kernel", "perm": "Permutation"}[exp])
    ax.set_xticks(range(len(bins) - 1)); ax.set_xticklabels(["<.5", ".5-1", "1-2", "2-3", "3-5", "5-10", ">10"], fontsize=6)
    ax.set_xlabel(r"normalised rank-3/4 gap $g_i$"); ax.set_ylabel(r"instance top-3 overlap $O_3(i)$")
    ax.set_ylim(0.7, 1.02); ax.set_title("near-ties drive disagreement"); ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig_scaling.pdf")); fig.savefig("/tmp/fig_scaling.png", dpi=110)
    plt.close(fig)


def fig_sources():
    t = pd.read_csv(os.path.join(OUT, "h5_sources.csv"))
    t = t[t.ds != "arrhythmia"]
    labs, vals = [], {k: [] for k in ["A", "Bg", "F1", "Fm"]}
    for _, r in t.iterrows():
        labs.append(f"{r.ds.replace('acs_', 'acs-')}\n{NAME[r.model]}")
        for k in vals:
            vals[k].append(r.get(k, np.nan))
    x = np.arange(len(labs))
    fig, ax = plt.subplots(figsize=(7.0, 2.7))
    names = {"A": "explainer noise (fixed background)", "Bg": "background re-draw", "F1": "refit, single runs",
             "Fm": "refit, run-averaged"}
    cols = {"A": "#2a78d6", "Bg": "#eb6834", "F1": "#1baf7a", "Fm": "#e87ba4"}
    for i, k in enumerate(vals):
        ax.bar(x + (i - 1.5) * 0.2, vals[k], 0.18, color=cols[k], label=names[k])
    labs = [l.replace("\n", " ") for l in labs]
    ax.set_xticks(x); ax.set_xticklabels(labs, fontsize=6, rotation=60, ha="right", rotation_mode="anchor")
    ax.set_ylabel(r"top-3 disagreement $1-\bar O_3$")
    ax.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.22))
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig_sources.pdf")); fig.savefig("/tmp/fig_sources.png", dpi=110)
    plt.close(fig)


def fig_lev():
    """appendix: Kernel / Permutation / Leverage SHAP, O3 averaged over the 4 models, vs rows (non-exhaustive cells)."""
    fig, axs = plt.subplots(2, 3, figsize=(7.0, 3.9), sharey=True)
    sty = {"kern": ("#2a78d6", "o", "-", "Kernel"), "perm": ("#eb6834", "s", "--", "Permutation"), "lev": ("#1baf7a", "^", ":", "Leverage")}
    for ax, ds in zip(axs.ravel(), DATASETS):
        for e, (col, mk, ls, nm) in sty.items():
            q = cells[(cells.ds == ds) & (cells.exp == e)]
            g = q.groupby("c").agg(O3=("O3", "mean"), rows=("rows_mean", "mean"), exh=("exhaustive", "max")).reset_index()
            g = g[~g.exh.astype(bool)]
            ax.plot(g.rows, g.O3, color=col, marker=mk, ms=3, ls=ls, lw=1, label=nm)
        ax.axhline(0.9, color="k", lw=.7, ls=":")
        ax.set_xscale("log"); ax.set_title(DSN[ds]); ax.set_ylim(0.45, 1.02); ax.set_xlim(1e3, 1.5e6)
        ax.set_xticks([1e3, 1e4, 1e5, 1e6]); ax.set_xticklabels([r"$10^3$", r"$10^4$", r"$10^5$", r"$10^6$"]); ax.minorticks_off()
    for ax in axs[1]:
        ax.set_xlabel("model rows evaluated per run")
    for ax in axs[:, 0]:
        ax.set_ylabel(r"$\bar O_3$ (mean over 4 models)")
    axs[0, 0].legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig_lev.pdf")); fig.savefig("/tmp/fig_lev.png", dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    for f in [fig_budget, fig_scaling, fig_sources, fig_lev]:
        try:
            f(); print(f.__name__, "ok")
        except Exception as e:
            import traceback; traceback.print_exc(); print(f.__name__, "FAILED", e)

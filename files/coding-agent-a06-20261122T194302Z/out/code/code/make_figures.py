"""Figures and LaTeX number macros from results/tables/*.csv. usage: python make_figures.py TABLE_DIR FIG_DIR"""
import sys, os, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
T, F = sys.argv[1], sys.argv[2]; os.makedirs(F, exist_ok=True)
gap = pd.read_csv(f"{T}/gap.csv"); met = pd.read_csv(f"{T}/methods.csv"); clm = pd.read_csv(f"{T}/claims.csv"); cmp_ = pd.read_csv(f"{T}/compare.csv")
pred = pd.read_csv(f"{T}/gauss_pred.csv") if os.path.exists(f"{T}/gauss_pred.csv") else None
OI = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000"]   # Okabe-Ito (colour-blind safe)
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25, "lines.linewidth": 1.4,
                     "legend.frameon": False, "figure.dpi": 150})
LAB = {"m0": "naive", "m1_0.2": "holdout 20%", "m1_0.5": "holdout 50%", "m2": "5-fold cross-fit", "m3": "bootstrap corr.", "m4": "max-t band",
       "m5": "hybrid cond.", "m5c": "conditional", "m6": "fresh +50%", "m8": "EB shrinkage"}

def save(fig, fname):
    fig.savefig(f"{F}/{fname}.pdf")
    if os.environ.get("PNG_DIR"): os.makedirs(os.environ["PNG_DIR"], exist_ok=True); fig.savefig(f"{os.environ['PNG_DIR']}/{fname}.png", dpi=110)

def fig_gap(world, fname):
    g = gap[(gap.world == world) & (gap["proc"] == "grid") & gap.m.isin([2, 5, 15, 45, 90])]
    fig, ax = plt.subplots(1, 2, figsize=(6.6, 2.5))
    for c, m in zip(OI, [2, 5, 15, 45, 90]):
        d = g[g.m == m].sort_values("n"); ax[0].errorbar(d.n, d.gap, 1.96 * d.gap_se, color=c, marker="o", ms=3, capsize=2, label=f"m={m}")
        if pred is not None:
            p = pred[(pred.world == world) & (pred.m == m)].sort_values("n"); ax[0].plot(p.n, p.pred, color=c, ls=":", lw=1)
    ax[0].set_xscale("log"); ax[0].set_yscale("log"); ax[0].set_xticks([50, 100, 200, 400]); ax[0].set_xticklabels([50, 100, 200, 400]); ax[0].xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter()); ax[0].yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter()); ax[0].set_yticks([0.3, 0.5, 1, 2, 4, 8]); ax[0].set_yticklabels([0.3, 0.5, 1, 2, 4, 8])
    ax[0].set_xlabel("search-set size n"); ax[0].set_ylabel("selection gap (pp)"); ax[0].legend(ncol=1, fontsize=6.5)
    for c, n in zip(OI, [50, 100, 200, 400]):
        d = g[g.n == n].sort_values("m"); ax[1].errorbar(d.m, d.gap, 1.96 * d.gap_se, color=c, marker="o", ms=3, capsize=2, label=f"n={n}")
    ax[1].set_xscale("log"); ax[1].set_xticks([2, 5, 15, 45, 90]); ax[1].set_xticklabels([2, 5, 15, 45, 90])
    ax[1].set_xlabel("candidates searched m"); ax[1].set_ylabel("selection gap (pp)"); ax[1].legend(fontsize=6.5)
    fig.tight_layout(); save(fig, fname); plt.close(fig)

def fig_methods(world, m, fname, proc="grid", methods=("m0", "m1_0.5", "m2", "m3", "m4", "m5", "m6", "m8")):
    d = met[(met.world == world) & (met["proc"] == proc) & (met.m == m)]
    fig, ax = plt.subplots(1, 3, figsize=(6.9, 2.5)); hs = []
    for c, k in zip(OI + ["#999999"], methods):
        x = d[d.method == k].sort_values("n")
        if len(x) == 0: continue
        ls = "--" if k == "m8" else "-"
        h = ax[0].errorbar(x.n, x.bias, 1.96 * x.bias_se, color=c, ls=ls, marker="o", ms=3, capsize=1.5, label=LAB[k] + ("$^\\dagger$" if k == "m8" else ""))
        ax[1].plot(x.n, x.cover * 100, color=c, ls=ls, marker="o", ms=3); ax[2].plot(x.n, x.width, color=c, ls=ls, marker="o", ms=3)
    ax[0].axhline(0, color="k", lw=0.6); ax[1].axhline(95, color="k", lw=0.6, ls=":")
    for a_, t in zip(ax, ["bias (pp)", "coverage of nominal 95% CI (%)", "mean CI width (pp)"]):
        a_.set_xscale("log"); a_.set_xticks([50, 100, 200, 400]); a_.set_xticklabels([50, 100, 200, 400]); a_.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter()); a_.set_xlabel("search-set size n"); a_.set_ylabel(t)
    hd, lb = ax[0].get_legend_handles_labels(); fig.legend(hd, lb, loc="lower center", ncol=4, fontsize=6.5, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.14, 1, 1)); save(fig, fname); plt.close(fig)

def fig_claims(world, fname):
    d = clm[(clm.world == world)]
    fig, ax = plt.subplots(1, 2, figsize=(6.4, 2.3))
    for a, (b, mm) in zip(ax, [("oracle", 89), ("default", 89)]):
        x = d[(d.baseline == b) & (d.m == mm)]
        for c, k, l in zip(OI, ["claim_naive", "claim_holdout", "claim_maxt"], ["naive", "holdout 50%", "max-t band"]):
            y = x[x.method == k].sort_values("n"); a.plot(y.n, y.false_claim_rate * 100, marker="o", ms=3, color=c, label=l)
        a.axhline(5, color="k", lw=0.6, ls="--"); a.set_xscale("log"); a.set_xticks([50, 100, 200, 400]); a.set_xticklabels([50, 100, 200, 400]); a.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        a.set_xlabel("n"); a.set_ylabel("false 'tuned > baseline' claims (%)"); a.set_title(f"{b} baseline, m={mm}", fontsize=8)
    ax[0].legend(fontsize=6.5); fig.tight_layout(); save(fig, fname); plt.close(fig)

def fig_adaptive(world, fname):
    g = gap[(gap.world == world) & gap.proc.isin(["grid", "sh", "coord"]) & (gap.n.isin([100, 200, 400]))]
    fig, ax = plt.subplots(1, 1, figsize=(3.3, 2.3))
    for c, (p, m, l) in zip(OI, [("grid", 90, "grid m=90"), ("sh", 90, "succ. halving m=90"), ("coord", 90, "coord. ascent"), ("grid", 15, "grid m=15"), ("sh", 15, "succ. halving m=15")]):
        d = g[(g["proc"] == p) & (g.m == m)].sort_values("n"); ax.errorbar(d.n, d.gap, 1.96 * d.gap_se, color=c, marker="o", ms=3, capsize=2, label=l)
    ax.set_xscale("log"); ax.set_xticks([100, 200, 400]); ax.set_xticklabels([100, 200, 400]); ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter()); ax.set_xlabel("n"); ax.set_ylabel("selection gap (pp)"); ax.legend(fontsize=6)
    fig.tight_layout(); save(fig, fname); plt.close(fig)

if __name__ == "__main__":
    for w in ["r15", "r05"]:
        if (gap.world == w).any():
            fig_gap(w, f"gap_{w}"); fig_methods(w, 90, f"methods_{w}_m90"); fig_methods(w, 15, f"methods_{w}_m15"); fig_claims(w, f"claims_{w}"); fig_adaptive(w, f"adaptive_{w}")

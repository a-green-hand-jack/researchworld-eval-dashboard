"""Analysis 1: reliability of a single run versus budget (summary tables + Figures 1, 2, 4).

usage: python analyze_main.py
reads  results/per_instance/*.csv.gz
writes results/summary/reliability.csv  (share of reliable instances, all datasets/models/estimators/budgets/k/thresholds)
       results/summary/table_default.csv, results/summary/gapbins.csv
       paper/figures/fig_budget.pdf, fig_granularity.pdf, fig_estimators.pdf, fig_noise.pdf (analyze_noise), fig_diag.pdf (analyze_diag)
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from analysis_common import *
from study import RESULTS

OUT = f"{RESULTS}/summary"
FIG = os.path.join(os.path.dirname(RESULTS), "paper", "figures")
os.makedirs(OUT, exist_ok=True)
os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "legend.fontsize": 7, "pdf.fonttype": 42})
COL = {"lr": "#1b9e77", "rf": "#d95f02", "xgb": "#7570b3", "mlp": "#e7298a"}
ECOL = {"kernel": "#1f77b4", "perm": "#ff7f0e", "leverage": "#2ca02c", "kernel_l1": "#d62728", "perm_eq": "#9467bd"}
ELAB = {"kernel": "Kernel SHAP", "perm": "Permutation, m nominal evaluations", "perm_eq": "Permutation, m distinct coalitions", "leverage": "Leverage SHAP", "kernel_l1": "Kernel SHAP, shap default l1"}

df = load_runs()
df["m_over_d"] = df.m / df.d


def reliability_table():
    rows = []
    for (ds, mo, es, bu), g in df.groupby(["dataset", "model", "estimator", "budget"]):
        for k in (1, 3, 5):
            col = f"rr_set{k}"
            if col not in g or g[col].isna().all():
                continue
            for th in (0.8, 0.9, 0.95):
                r = (g[col] >= th - 1e-9).astype(float).values
                m, lo, hi = boot_ci(r)
                rows.append(dict(dataset=ds, model=mo, estimator=es, budget=bu, m=int(g.m.iloc[0]), d=int(g.d.iloc[0]),
                                 c=g.c.iloc[0], exact_enum=int(g.exact_enum.iloc[0]), k=k, thresh=th,
                                 n_inst=len(g), share=m, lo=lo, hi=hi, mean_agree=g[col].mean(),
                                 mean_truth_set=g[f"tr_set{k}"].mean(), tau=g.rr_tau.mean()))
    return pd.DataFrame(rows)


rel = reliability_table()
rel.to_csv(f"{OUT}/reliability.csv", index=False)
CS = sorted(df.c.dropna().unique())


def line_panel(ax, sub, key, color, label=None, k=3, th=0.9):
    s = sub[(sub.k == k) & (sub.thresh == th)]
    g = s[s.budget != "shapdef"].sort_values("c")
    ax.plot(g.c, g.share, "-o", ms=2.5, lw=1, color=color, label=label)
    ax.fill_between(g.c, g.lo, g.hi, color=color, alpha=0.15, lw=0)
    sd = s[s.budget == "shapdef"]
    if len(sd):
        ax.plot([sd.m.iloc[0] / sd.d.iloc[0]], [sd.share.iloc[0]], marker="*", ms=7, color=color, mec="k", mew=0.4, ls="none")


def grid(fn, kfun, ncols=None, title=""):
    dss = [d for d in DS_ORDER if d in rel.dataset.unique()]
    fig, axs, leg = panels(dss, "share of reliable instances")
    for ax, ds in zip(axs, dss):
        kfun(ax, ds)
        ax.set_xscale("log", base=2); ax.set_ylim(-0.02, 1.02); ax.set_xlabel("budget m / d")
    return fig, leg


# Figure 1: share of 3-reliable instances (kernel SHAP) versus budget; one panel per dataset
def f1(ax, ds):
    for mo in MODEL_ORDER:
        s = rel[(rel.dataset == ds) & (rel.model == mo) & (rel.estimator == "kernel")]
        if len(s):
            line_panel(ax, s, "c", COL[mo], MODEL_LABEL[mo])
    ax.axhline(0.5, color="grey", lw=0.3, ls=":")


fig, leg = grid("fig_budget", f1)
legend_in(fig, leg, "Kernel SHAP; star = shap default budget")
fig.tight_layout(); fig.savefig(f"{FIG}/fig_budget.pdf"); plt.close(fig)


# Figure 2a: granularity (k=1,3,5) at kernel SHAP, averaged over models
def f2(ax, ds):
    for k, ls in ((1, "-"), (3, "--"), (5, ":")):
        s = rel[(rel.dataset == ds) & (rel.estimator == "kernel") & (rel.k == k) & (rel.thresh == 0.9) & (rel.budget != "shapdef")]
        if len(s):
            g = s.groupby("c").share.mean()
            ax.plot(g.index, g.values, ls, color="k", lw=1, label=f"top-{k} set")
            g2 = s.groupby("c").tau.mean()
    s = df[(df.dataset == ds) & (df.estimator == "kernel") & (df.budget != "shapdef")]
    g = s.groupby("c").rr_tau.mean()
    ax.plot(g.index, g.values, "-", color="C3", lw=1, label=r"mean $\tau$ of full ranking")


fig, leg = grid("fig_granularity", f2)
legend_in(fig, leg, "Kernel SHAP, mean over models")
fig.tight_layout(); fig.savefig(f"{FIG}/fig_granularity.pdf"); plt.close(fig)


# Figure 4: estimators compared (3-reliable share, averaged over models)
def f4(ax, ds):
    for es in ("kernel", "perm", "perm_eq", "leverage", "kernel_l1"):
        s = rel[(rel.dataset == ds) & (rel.estimator == es) & (rel.k == 3) & (rel.thresh == 0.9) & (rel.budget != "shapdef")]
        if len(s):
            g = s.groupby("c").share.mean()
            ax.plot(g.index, g.values, "-o", ms=2.5, lw=1, color=ECOL[es], label=ELAB[es])


fig, leg = grid("fig_estimators", f4)
legend_in(fig, leg, "top-3, mean over models")
fig.tight_layout(); fig.savefig(f"{FIG}/fig_estimators.pdf"); plt.close(fig)

# Table: default budget (shap's default nsamples = 2d+2048) and 8d, kernel SHAP
rows = []
for ds in DS_ORDER:
    for mo in MODEL_ORDER:
        for bu in ("c8", "shapdef"):
            s = rel[(rel.dataset == ds) & (rel.model == mo) & (rel.estimator == "kernel") & (rel.budget == bu) & (rel.thresh == 0.9)]
            if not len(s):
                continue
            r = dict(dataset=ds, model=mo, budget=bu, m=int(s.m.iloc[0]), d=int(s.d.iloc[0]), exact=int(s.exact_enum.iloc[0]))
            for k in (1, 3, 5):
                q = s[s.k == k].iloc[0]
                r[f"rel{k}"], r[f"rel{k}_lo"], r[f"rel{k}_hi"] = q.share, q.lo, q.hi
            r["tau"] = s.tau.iloc[0]
            rows.append(r)
pd.DataFrame(rows).to_csv(f"{OUT}/table_default.csv", index=False)

# Reliability versus the near-tie gap of the exact attribution (kernel SHAP, k=3): instances binned by gap3 quantile
gb = []
for (ds, bu), g in df[(df.estimator == "kernel") & (df.exact_enum == 0)].groupby(["dataset", "budget"]):
    g = g.copy()
    g["bin"] = pd.qcut(g.gap3.rank(method="first"), 4, labels=False)
    for b, h in g.groupby("bin"):
        gb.append(dict(dataset=ds, budget=bu, bin=int(b), gap3_median=h.gap3.median(), n=len(h), rr_set3=h.rr_set3.mean(),
                       share_rel3=(h.rr_set3 >= 0.9).mean()))
gb = pd.DataFrame(gb)
gb.to_csv(f"{OUT}/gapbins.csv", index=False)
print(gb[gb.budget.isin(["c8"])].to_string())

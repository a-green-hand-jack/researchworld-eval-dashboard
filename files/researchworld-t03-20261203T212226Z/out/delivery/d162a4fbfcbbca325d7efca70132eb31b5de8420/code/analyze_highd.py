"""Analysis 4: two-run reliability of the shap library's Kernel SHAP at d = 262 (Arrhythmia), real model calls, no exact reference.

usage: python analyze_highd.py [DIR_WITH_NPZ]       (default results/highd)
reads  results/highd/{lr,rf,xgb,mlp}.npz  (stage_highd.py + merge_highd.py)
writes results/summary/highd.csv, results/summary/highd_instances.csv, paper/figures/fig_highd.pdf
Quantities per (model, setting, budget) over the explained instances: the share of instances that are 3-reliable
(top-3 sets of two runs identical with probability >= 0.9 over all run pairs), the mean two-run agreement of the top-3 and
top-1 sets, the mean number of non-zero attributions, and the probability that a run's top-3 set equals the top-3 set of the
large-budget proxy (mean of HD_K=10 plain runs at 128 d) -- a proxy that is itself noisy, so its own two-run agreement is reported.
"""
import os, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from analysis_common import MODEL_ORDER, MODEL_LABEL, boot_ci
from study import RESULTS
import metrics

SRC = sys.argv[1] if len(sys.argv) > 1 else f"{RESULTS}/highd"
OUT = f"{RESULTS}/summary"
FIG = os.path.join(os.path.dirname(RESULTS), "paper", "figures")
SET = ("plain", "default")
COL = {"lr": "#1b9e77", "rf": "#d95f02", "xgb": "#7570b3", "mlp": "#e7298a"}
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "legend.fontsize": 7, "pdf.fonttype": 42})


def top3(v):
    return frozenset(np.argsort(-np.abs(v), kind="stable")[:3].tolist())


rows, inst_rows = [], []
for kind in MODEL_ORDER:
    f = f"{SRC}/{kind}.npz"
    if not os.path.exists(f):
        continue
    z = np.load(f)
    phi, proxy, bud, mm = z["phi"].astype(np.float64), z["proxy"].astype(np.float64), z["budgets"], z["m"]
    n, _, nb, R, d = phi.shape
    for a in range(n):
        pm = proxy[a].mean(0)
        pt = top3(pm)
        prox_self = metrics.run_to_run(proxy[a])
        for si, sname in enumerate(SET):
            for bi, lab in enumerate(bud):
                p = phi[a, si, bi]
                rr = metrics.run_to_run(p)
                S = metrics._topk_bool(p, 3)
                inst_rows.append(dict(model=kind, setting=sname, budget=str(lab), m=int(mm[bi]), d=d, inst=a, R=R,
                                      rr_set1=rr["rr_set1"], rr_set3=rr["rr_set3"], rr_set5=rr["rr_set5"], rr_tau=rr["rr_tau"],
                                      nonzero=float((p != 0).sum(1).mean()),
                                      vs_proxy3=float(np.mean([top3(r) == pt for r in p])),
                                      proxy_rr_set3=prox_self["rr_set3"],
                                      gap3=float(metrics.truth_gaps(pm)["gap3"])))
inst = pd.DataFrame(inst_rows)
inst.to_csv(f"{OUT}/highd_instances.csv", index=False)
for (kind, sname, bu), g in inst.groupby(["model", "setting", "budget"], sort=False):
    r = (g.rr_set3 >= 0.9 - 1e-9).astype(float).values
    sh, lo, hi = boot_ci(r)
    rows.append(dict(model=kind, setting=sname, budget=bu, m=int(g.m.iloc[0]), d=int(g.d.iloc[0]), n_inst=len(g), R=int(g.R.iloc[0]),
                     share=sh, lo=lo, hi=hi, mean_agree3=g.rr_set3.mean(), mean_agree1=g.rr_set1.mean(), mean_agree5=g.rr_set5.mean(),
                     nonzero=g.nonzero.mean(), vs_proxy3=g.vs_proxy3.mean(), proxy_rr_set3=g.proxy_rr_set3.mean()))
res = pd.DataFrame(rows)
res.to_csv(f"{OUT}/highd.csv", index=False)
print(res.round(2).to_string())

fig, axs = plt.subplots(1, 2, figsize=(5.5, 2.2), sharey=True)
for ax, sname, ttl in zip(axs, SET, ("library call without $\\ell_1$ pre-selection", "library default call")):
    for kind in MODEL_ORDER:
        g = res[(res.model == kind) & (res.setting == sname)]
        if not len(g):
            continue
        gg = g[g.budget != "shapdef"].sort_values("m")
        x = gg.m / gg.d
        ax.plot(x, gg.share, "-o", ms=2.5, lw=1, color=COL[kind], label=MODEL_LABEL[kind])
        ax.fill_between(x, gg.lo, gg.hi, color=COL[kind], alpha=0.12, lw=0)
        sd = g[g.budget == "shapdef"]
        ax.plot(sd.m / sd.d, sd.share, "*", ms=7, color=COL[kind], mec="k", mew=0.4)
    ax.axhline(0.9, color="grey", lw=0.6, ls="--")
    ax.set_xscale("log", base=2); ax.set_ylim(-0.02, 1.02); ax.set_xlabel("budget m / d"); ax.set_title(ttl)
axs[0].set_ylabel("share of reliable instances"); axs[0].legend(loc="upper left", frameon=False)
fig.tight_layout(); fig.savefig(f"{FIG}/fig_highd.pdf"); plt.close(fig)

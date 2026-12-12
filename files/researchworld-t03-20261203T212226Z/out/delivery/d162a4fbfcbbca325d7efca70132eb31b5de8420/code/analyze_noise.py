"""Analysis 3: how large is the run-to-run noise relative to other sources of variation of the explanation?

Sources (all for the top-k set by |phi|, same instances, same metric = P(identical top-k set)):
  run      two independent runs of the estimator at budget m (kernel SHAP; m = 8d and shap's default 2d+2048)
  refit    exact attribution of the main model vs. exact attribution of a model refit on a bootstrap resample of the training set
  backgr   exact attribution under two different random draws of the 50-row background set (same model)
usage: python analyze_noise.py
writes results/summary/noise_sources.csv, paper/figures/fig_noise.pdf
"""
import os, glob
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from analysis_common import *
from study import RESULTS
import metrics

OUT = f"{RESULTS}/summary"
FIG = os.path.join(os.path.dirname(RESULTS), "paper", "figures")
runs = load_runs()
runs = runs[runs.estimator == "kernel"]
mult = pd.concat([pd.read_csv(f) for f in glob.glob(f"{RESULTS}/multiplicity/*.csv")], ignore_index=True)

rows = []
for (ds, mo), g in mult.groupby(["dataset", "model"]):
    for k in (1, 3, 5):
        pi = g.groupby("inst")[f"set{k}"].mean()                       # per-instance P(same top-k as main model), over bootstrap refits
        _, lo, hi = boot_ci(pi.values)
        rows.append(dict(dataset=ds, model=mo, k=k, source="refit", n_inst=len(pi), agree=pi.mean(), lo=lo, hi=hi, n_refits=g.variant.nunique(),
                         tau=g.tau.mean(), share90=(pi >= 0.9).mean()))
    for bu in ("c4", "c8", "c16", "shapdef"):
        r = runs[(runs.dataset == ds) & (runs.model == mo) & (runs.budget == bu)]
        for k in (1, 3, 5):
            _, lo, hi = boot_ci(r[f"rr_set{k}"].values)
            rows.append(dict(dataset=ds, model=mo, k=k, source=f"run_{bu}", n_inst=len(r), agree=r[f"rr_set{k}"].mean(), lo=lo, hi=hi, tau=r.rr_tau.mean(),
                             share90=(r[f"rr_set{k}"] >= 0.9).mean()))
for f in sorted(glob.glob(f"{RESULTS}/background/*.npz")):
    ds, mo, _ = split_name(os.path.basename(f)[:-4])
    z = np.load(f)["phi"]                                               # (K, inst, d)
    K, n, d = z.shape
    per = {k: np.zeros(n) for k in (1, 3, 5)}
    tau = np.zeros(n)
    for i in range(n):
        o = metrics.run_to_run(z[:, i, :])
        for k in per:
            per[k][i] = o[f"rr_set{k}"]
        tau[i] = o["rr_tau"]
    for k in per:
        _, lo, hi = boot_ci(per[k])
        rows.append(dict(dataset=ds, model=mo, k=k, source="backgr", n_inst=n, agree=per[k].mean(), lo=lo, hi=hi, n_refits=np.nan, tau=tau.mean(),
                         share90=(per[k] >= 0.9).mean()))
res = pd.DataFrame(rows)
res.to_csv(f"{OUT}/noise_sources.csv", index=False)
pd.set_option("display.width", 200)
print(res[res.k == 3].pivot_table(index=["dataset", "model"], columns="source", values="agree").round(3).to_string())

# Figure 3: top-3 set agreement by source
srcs = [("run_c8", "run, m=8d"), ("run_shapdef", "run, shap default"), ("backgr", "background redraw"), ("refit", "bootstrap refit")]
scol = ["#9ecae1", "#3182bd", "#fdae6b", "#e6550d"]
dss = [d for d in DS_ORDER if d in res.dataset.unique()]
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "legend.fontsize": 7, "pdf.fonttype": 42})
fig, axs, leg = panels(dss, "P(identical top-3 set)")
for ax, ds in zip(axs, dss):
    for j, mo in enumerate(MODEL_ORDER):
        for s_, (key, lab) in enumerate(srcs):
            q = res[(res.dataset == ds) & (res.model == mo) & (res.k == 3) & (res.source == key)]
            if len(q):
                ax.bar(j + (s_ - 1.5) * 0.2, q.agree.iloc[0], 0.2, color=scol[s_], label=lab)
                ax.errorbar(j + (s_ - 1.5) * 0.2, q.agree.iloc[0], yerr=[[q.agree.iloc[0] - q.lo.iloc[0]], [q.hi.iloc[0] - q.agree.iloc[0]]],
                            color="k", lw=0.6, capsize=1)
    ax.set_xticks(range(4)); ax.set_xticklabels([MODEL_LABEL[m] for m in MODEL_ORDER]); ax.set_ylim(0, 1.02)
legend_in(fig, leg, "agreement of two top-3 sets")
fig.tight_layout(); fig.savefig(f"{FIG}/fig_noise.pdf")

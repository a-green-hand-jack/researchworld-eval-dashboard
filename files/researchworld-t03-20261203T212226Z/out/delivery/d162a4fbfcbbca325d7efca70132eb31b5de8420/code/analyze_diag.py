"""Analysis 2: comparison standards from the raw runs: (a) global-importance and chance baselines for the top-k set,
(b) the two-run diagnostic (do two independent runs at budget m agree on the top-3 set?).

usage: python analyze_diag.py
reads  results/raw/*.npz (R=100 independent runs per instance and budget), results/exact/*.npz
writes results/summary/baselines.csv, results/summary/diagnostic.csv, paper/figures/fig_diag.pdf
"""
import os, glob
from math import comb
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from analysis_common import *
from study import RESULTS, WORK, R

OUT = f"{RESULTS}/summary"
FIG = os.path.join(os.path.dirname(RESULTS), "paper", "figures")
os.makedirs(OUT, exist_ok=True)
K = 3


def topk(a, k=K):
    return np.sort(np.argsort(-np.abs(a), axis=-1, kind="stable")[..., :k], axis=-1)


def same(a, b):
    return (topk(a) == topk(b)).all(-1)


base, diag = [], []
for f in sorted(glob.glob(f"{RESULTS}/raw/*_kernel.npz")):
    ds, mo, es = split_name(os.path.basename(f)[:-4])
    z = np.load(f)
    phi, bud, ms = z["phi"].astype(np.float64), list(z["budgets"]), z["m"]       # (inst, nb, R, d)
    ex = np.load(f"{RESULTS}/exact/{ds}_{mo}.npz")["phi"][0][:phi.shape[0]]       # (inst, d), variant 0 = main model
    n, nb, _, d = phi.shape
    glob_rank = np.abs(ex).mean(0)                                               # global importance = mean |phi*| over the instances
    gl = same(np.broadcast_to(glob_rank, ex.shape), ex)
    # shuffled-column (permutation) importance proxy is not used; chance = 1 / C(d,3)
    for bi, bu in enumerate(bud):
        single = same(phi[:, bi, :, :], ex[:, None, :])                          # (inst, R)
        r = dict(dataset=ds, model=mo, budget=bu, m=int(ms[bi]), d=d, chance=1 / comb(d, K), global_rank_set3=gl.mean(),
                 single_run_set3=single.mean(), exact_enum=int(ms[bi] >= 2 ** d - 2))
        base.append(r)
        # two-run diagnostic with disjoint run pairs (r, r+R/2)
        h = R // 2
        a, b = phi[:, bi, :h], phi[:, bi, h:2 * h]
        agree = same(a, b)                                                       # (inst, h): not flagged
        ca, cb = same(a, ex[:, None, :]), same(b, ex[:, None, :])
        cp = same((a + b) / 2, ex[:, None, :])
        correct1 = np.concatenate([ca, cb], 1)
        ag2 = np.concatenate([agree, agree], 1)
        # a run of the same total cost as the pair: the run at the next budget on the grid when m doubles
        nxt = same(phi[:, bi + 1, :h], ex[:, None, :]).mean() if (bi + 1 < nb and ms[bi + 1] == 2 * ms[bi]) else np.nan
        diag.append(dict(dataset=ds, model=mo, budget=bu, m=int(ms[bi]), d=d, exact_enum=r["exact_enum"],
                         p_flag=1 - agree.mean(), single_correct=correct1.mean(),
                         single_correct_unflagged=correct1[ag2].mean() if ag2.any() else np.nan,
                         single_correct_flagged=correct1[~ag2].mean() if (~ag2).any() else np.nan,
                         recall_wrong=(~correct1 & ~ag2).sum() / max((~correct1).sum(), 1),     # share of wrong runs that are flagged
                         pooled_correct=cp.mean(), pooled_correct_flagged=cp[~agree].mean() if (~agree).any() else np.nan,
                         single_at_2m_correct=nxt))
base, diag = pd.DataFrame(base), pd.DataFrame(diag)
base.to_csv(f"{OUT}/baselines.csv", index=False)
diag.to_csv(f"{OUT}/diagnostic.csv", index=False)
pd.set_option("display.width", 250)
print(diag[diag.budget.isin(["c4", "c8", "c16"])].round(3).to_string())
print(base[base.budget.isin(["c8", "shapdef"])].round(3).to_string())

# Figure 3: the two-run diagnostic, averaged over a FIXED set of cells: budgets 2d..16d, at which none of the 20 (dataset, model)
# cells is an exact enumeration (Pima is from 32d), so the cell set does not change along the x axis.
# The one-run-of-budget-2m curve is drawn up to 8d only: 2m = 32d is an exact enumeration for Pima.
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "legend.fontsize": 6.5, "pdf.fonttype": 42})
dg = diag[(diag.budget != "shapdef")].copy()
dg["c"] = dg.budget.str[1:].astype(float)
dg = dg[dg.c <= 16]
assert (dg.exact_enum == 0).all() and dg.groupby("c").size().nunique() == 1
g = dg.groupby("c").mean(numeric_only=True)
g.loc[g.index > 8, "single_at_2m_correct"] = np.nan
fig, (a1, a2) = plt.subplots(1, 2, figsize=(5.5, 2.5))
a1.plot(g.index, g.single_correct, "-o", ms=2.5, lw=1, color="k", label="one run of budget $m$")
a1.plot(g.index, g.pooled_correct, "-o", ms=2.5, lw=1, color="C0", label="two runs pooled (cost $2m$)")
a1.plot(g.index, g.single_at_2m_correct, "--o", ms=2.5, lw=1, color="C1", label="one run of budget $2m$")
a1.set_ylabel("P(top-3 set equals exact)")
a2.plot(g.index, g.single_correct_unflagged, "-o", ms=2.5, lw=1, color="C2", label="runs not flagged")
a2.plot(g.index, g.single_correct_flagged, "-o", ms=2.5, lw=1, color="C3", label="runs flagged")
a2.plot(g.index, g.p_flag, ":", color="grey", label="share flagged")
for a in (a1, a2):
    a.set_xscale("log", base=2); a.set_xlabel("budget $m/d$ of each run"); a.set_ylim(0, 1.02); a.legend(frameon=False, loc="lower right")
fig.tight_layout(); fig.savefig(f"{FIG}/fig_diag.pdf")

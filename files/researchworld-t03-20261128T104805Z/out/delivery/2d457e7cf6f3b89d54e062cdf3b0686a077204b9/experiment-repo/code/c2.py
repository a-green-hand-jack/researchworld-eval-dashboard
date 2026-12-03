"""C2 (supporting): does B*(x) = c sigma^2(x) / gap^2(x) rank the instances by the budget they need?

Usage: python c2.py ../results/cell_german_GBDT_s0_logodds_r200.npz --out ../results/tables/c2.csv
Covert & Lee unbiased arm, R = 200 reruns on the 30 stratified German GBDT instances, budgets 512 to 4096 coalitions.
- gap(x) = |phi*|_(k) - |phi*|_(k+1) for k = 3 (the exact target);
- sigma^2(x) = sum over features of the rerun variance at the smallest budget (512), the predictor's unit;
  a run at budget B has variance sigma^2 * 512 / B, so the predicted budget is proportional to sigma^2 / gap^2;
- observed budget: the smallest budget at which the top-3 set of a rerun equals that of phi* in at least 90% of reruns
  (THRESH); instances that never reach it are not reached within 4096 coalitions: censored, coded 2 x the largest budget
  (8192), a sentinel that only ranks them above the grid (Spearman uses ranks; the slope and c use uncensored instances).
Output: Spearman rho between log(sigma^2 / gap^2) and the observed budget (bootstrap over instances), the factors alone
(-log gap, log sigma^2) as baselines, the share of instances per observed budget, and the 4-budget accuracy profile of
each instance (for the floors).
Proportionality: the log of the observed budget on the predictor, Theil-Sen slope over the uncensored instances
(bootstrap over them); a proportional law B* = c sigma^2 / gap^2 has slope 1. c_i = B_i gap_i^2 / sigma2_i for the
uncensored instances: median and interquartile range.
"""
import argparse
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from analyze import topk

K = 3
THRESH = 0.9
BOOT = 2000


def load(path):
    z = np.load(path, allow_pickle=True)
    phi = z["phi"][:, 0]  # (n, B, R, d): the single arm of the cell
    target = z["target"]
    budgets = [int(b) for b in z["budgets"]]
    return phi, target, budgets


def per_instance(phi, target, budgets):
    n, B, R, d = phi.shape
    acc = np.zeros((n, B))
    for i in range(n):
        tk = topk(target[i], K)
        for b in range(B):
            acc[i, b] = np.mean([topk(phi[i, b, r], K) == tk for r in range(R)])
    a = np.sort(np.abs(target), axis=1)[:, ::-1]
    gap = a[:, K - 1] - a[:, K]
    sigma2 = phi[:, 0].var(axis=1, ddof=1).sum(axis=1)
    pred = np.log(sigma2 / gap ** 2)
    obs = np.full(n, 2 * max(budgets))
    for i in range(n):
        ok = np.flatnonzero(acc[i] >= THRESH)
        if ok.size:
            obs[i] = budgets[ok[0]]
    return acc, gap, sigma2, pred, obs


def theil_sen(x, y):
    """Median of the pairwise slopes (Theil-Sen)."""
    i, j = np.triu_indices(len(x), k=1)
    ok = x[j] != x[i]
    return np.median((y[j] - y[i])[ok] / (x[j] - x[i])[ok])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    phi, target, budgets = load(args.file)
    acc, gap, sigma2, pred, obs = per_instance(phi, target, budgets)
    n = len(pred)
    rho, p = spearmanr(pred, np.log2(obs))
    rng = np.random.default_rng(0)
    idx = rng.integers(0, n, size=(BOOT, n))
    boots = np.array([spearmanr(pred[s], np.log2(obs[s]))[0] for s in idx])
    lo, hi = np.nanquantile(boots, [0.025, 0.975])
    rows = [dict(kind="spearman", name="log(sigma2/gap2) vs log2 observed budget", value=rho, lo=lo, hi=hi, count=n)]
    # baselines: each factor of the predictor alone, on the same bootstrap draws (gap alone: -log gap; sigma2 alone)
    for name, x in (("-log gap alone", -np.log(gap)), ("log sigma2 alone", np.log(sigma2))):
        base = spearmanr(x, np.log2(obs))[0]
        bb = np.array([spearmanr(x[s], np.log2(obs[s]))[0] for s in idx])
        blo, bhi = np.nanquantile(bb, [0.025, 0.975])
        rows.append(dict(kind="spearman", name=name + " vs log2 observed budget", value=base, lo=blo, hi=bhi, count=n))
    for b in budgets + [2 * max(budgets)]:
        rows.append(dict(kind="share_required", name=str(b), value=np.mean(obs == b), lo=np.nan, hi=np.nan, count=int(np.sum(obs == b))))
    for j, b in enumerate(budgets):
        rows.append(dict(kind="share_reliable", name=str(b), value=np.mean(acc[:, j] >= THRESH), lo=np.nan, hi=np.nan,
                         count=int(np.sum(acc[:, j] >= THRESH))))
    unc = obs < 2 * max(budgets)
    m = int(unc.sum())
    slope = theil_sen(pred[unc], np.log(obs[unc]))
    sl = np.array([theil_sen(pred[unc][s], np.log(obs[unc][s])) for s in rng.integers(0, m, size=(BOOT, m))])
    slo, shi = np.nanquantile(sl, [0.025, 0.975])
    rows.append(dict(kind="slope", name="Theil-Sen slope of log observed budget on log(sigma2/gap2), uncensored (proportional = 1)",
                     value=slope, lo=slo, hi=shi, count=m))
    c = obs[unc] * gap[unc] ** 2 / sigma2[unc]
    rows.append(dict(kind="c", name="median c = B gap2 / sigma2, uncensored", value=np.median(c), lo=np.quantile(c, 0.25),
                     hi=np.quantile(c, 0.75), count=m))
    rows.append(dict(kind="gap", name="median gap(x)", value=np.median(gap), lo=np.nan, hi=np.nan, count=n))
    rows.append(dict(kind="sigma2", name="median sigma2(x) at 512", value=np.median(sigma2), lo=np.nan, hi=np.nan, count=n))
    pd.DataFrame(rows).to_csv(args.out, index=False, float_format="%.4f")
    print(pd.DataFrame(rows).round(3).to_string())
    print("spearman p =", round(p, 4))
    print("accuracy by instance (rows = instances, cols = budgets):")
    print(np.round(acc, 2).T)


if __name__ == "__main__":
    main()

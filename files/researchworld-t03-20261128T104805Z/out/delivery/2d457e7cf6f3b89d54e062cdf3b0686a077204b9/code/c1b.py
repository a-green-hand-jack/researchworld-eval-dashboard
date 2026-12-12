"""C1b: does the in-run plug-in z predict which single covert_unbiased runs have the right top-k, beyond simple baselines?

Usage: python c1b.py ../results/cell_*.npz --out ../results/tables/c1b.csv
Each rerun of each instance at each budget is one build; it is correct when its top-k set equals the top-k of phi*.
Predictors (higher = more reliable), each scored by AUC for "correct" against "wrong":
- plugin_z: min pair z of the run's own SEs (the in-run statistic of certify.py, min_pair_z);
- true_z: the same statistic with the SE taken as the sd of the run over its reruns (the true-SE z);
- margin: |phi|_(k) - |phi|_(k+1) of the run, no SE;
- neg_se: minus the mean of the run's own SEs over the features (SE alone);
- target_gap: |phi*|_(k) - |phi*|_(k+1), the instance's true margin with no SE (an oracle, not observable in practice).
Differences plugin_z minus each baseline are paired over instances; cluster-bootstrap intervals over instances.
Also the share correct by plugin_z bin (< 1, 1 to 2, >= 2), pooled over instances and reruns: a cluster-bootstrap
interval over instances, the number of builds in the bin (count) and the number of instances that contribute to it
(n_instances).
"""
import argparse
import os
import numpy as np
import pandas as pd
from scipy.stats import rankdata

from analyze import ranking, topk
from certify import min_pair_z

ARM = "covert_unbiased"
KS = (1, 3)
BOOT = 1000
PREDICTORS = ["plugin_z", "true_z", "margin", "neg_se", "target_gap"]
BASELINES = ["true_z", "margin", "neg_se", "target_gap"]


def auc(score, correct):
    """Mann-Whitney AUC of score for correct against wrong builds; nan when one class is empty."""
    pos = score[correct == 1]
    neg = score[correct == 0]
    if len(pos) == 0 or len(neg) == 0:
        return np.nan
    r = rankdata(np.concatenate([pos, neg]))
    return (r[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def builds(z, a, k):
    """Per (instance, budget, rerun): correctness and predictors, as arrays of shape (n, B, R)."""
    phi, se, target = z["phi"][:, a], z["se"][:, a], z["target"]
    n, B, R, d = phi.shape
    out = {key: np.zeros((n, B, R)) for key in ["correct"] + PREDICTORS}
    for i in range(n):
        tk = topk(target[i], k)
        a_t = np.sort(np.abs(target[i]))[::-1]
        tgap = a_t[k - 1] - a_t[k]
        for b in range(B):
            sd = phi[i, b].std(axis=0, ddof=1)
            for r in range(R):
                p, s = phi[i, b, r], se[i, b, r]
                rk = ranking(p)
                pa = np.abs(p)[rk]
                out["correct"][i, b, r] = float(topk(p, k) == tk)
                out["plugin_z"][i, b, r] = min_pair_z(p, s, k)
                out["true_z"][i, b, r] = min_pair_z(p, sd, k)
                out["margin"][i, b, r] = pa[k - 1] - pa[k]
                out["neg_se"][i, b, r] = -s.mean()
                out["target_gap"][i, b, r] = tgap
    return out


def boot_aucs(bd, correct, rng):
    """Cluster bootstrap over instances: AUC of each predictor and paired differences to plugin_z."""
    n = correct.shape[0]
    idx = rng.integers(0, n, size=(BOOT, n))
    res = {p: np.empty(BOOT) for p in PREDICTORS}
    for t in range(BOOT):
        sel = idx[t]
        c = correct[sel].ravel()
        for p in PREDICTORS:
            res[p][t] = auc(bd[p][sel].ravel(), c)
    return res


def bin_ci(num, den, rng):
    """Cluster bootstrap over instances of sum(num) / sum(den), with per-instance counts num and den (builds nested)."""
    n = len(num)
    draws = rng.integers(0, n, size=(BOOT, n))
    num_b, den_b = num[draws].sum(axis=1), den[draws].sum(axis=1)
    ok = den_b > 0
    if not ok.any():
        return np.nan, np.nan
    return tuple(np.quantile(num_b[ok] / den_b[ok], [0.025, 0.975]))


def point_aucs(bd, correct):
    c = correct.ravel()
    return {p: auc(bd[p].ravel(), c) for p in PREDICTORS}


def analyse(path, rng):
    z = np.load(path, allow_pickle=True)
    arms = list(z["arms"])
    cell = os.path.basename(path).replace(".npz", "")
    if ARM not in arms:
        print(f"skip {cell}: no {ARM} arm")
        return []
    a = arms.index(ARM)
    rows = []
    for k in KS:
        bd = builds(z, a, k)
        correct = bd.pop("correct")
        budgets = [int(b) for b in z["budgets"]]
        for b, M in enumerate(budgets):
            c = correct[:, b, :]
            x = {p: bd[p][:, b, :] for p in PREDICTORS}
            n_wrong = int((c == 0).sum())
            base = dict(cell=cell, k=k, budget=M, n_builds=c.size, n_wrong=n_wrong)
            if n_wrong == 0 or n_wrong == c.size:
                rows.append(dict(base, kind="skip", name="", value=np.nan, lo=np.nan, hi=np.nan))
                continue
            point = point_aucs(x, c)
            boots = boot_aucs(x, c, rng)
            for p in PREDICTORS:
                lo, hi = np.nanquantile(boots[p], [0.025, 0.975])
                rows.append(dict(base, kind="auc", name=p, value=point[p], lo=lo, hi=hi))
            for p in BASELINES:
                d = point["plugin_z"] - point[p]
                dboot = boots["plugin_z"] - boots[p]
                lo, hi = np.nanquantile(dboot, [0.025, 0.975])
                rows.append(dict(base, kind="diff", name=f"plugin_z minus {p}", value=d, lo=lo, hi=hi))
            pz = x["plugin_z"]
            for lab, sel in [("z<1", pz < 1), ("1<=z<2", (pz >= 1) & (pz < 2)), ("z>=2", pz >= 2)]:
                cnt = int(sel.sum())
                share = c[sel].mean() if cnt else np.nan
                lo, hi = bin_ci((c * sel).sum(axis=1), sel.sum(axis=1), rng)
                n_inst = int(sel.any(axis=1).sum())
                rows.append(dict(base, kind="bin", name=lab, value=share, lo=lo, hi=hi, count=cnt, n_instances=n_inst))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = []
    for f in args.files:  # a fresh generator per file: each cell's intervals do not depend on which cells are passed
        rows += analyse(f, np.random.default_rng(0))
    pd.DataFrame(rows).to_csv(args.out, index=False, float_format="%.4f")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()

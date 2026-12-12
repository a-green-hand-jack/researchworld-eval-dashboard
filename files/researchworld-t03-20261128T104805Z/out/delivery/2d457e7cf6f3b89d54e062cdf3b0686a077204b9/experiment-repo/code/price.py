"""C4b, the price of certification: rows an SE-certified unbiased run needs to certify top-k, against the rows an
efficient estimator needs to be right without a certificate, per instance, at equal masked-input evaluations.

Usage: python price.py ../results/cell_*.npz --out ../results/tables/price.csv

Per instance i and budget level b (rows = model evaluations the arm requested, averaged over reruns):
- certified share c(b): share of the 20 reruns whose covert_unbiased run passes the se_bonf rule (certify.py,
  Bonferroni over the k (d - k) pairs at DELTA); the instance certifies at the first level with c(b) >= 1/2,
  so the run that a practitioner would deliver is certified in the typical case;
- right share a(b): share of the reruns of an efficient arm whose top-k set equals the exact top-k; the instance is
  right without a certificate at the first level with a(b) >= 1 - DELTA (19 of 20 reruns at DELTA = 0.05).
The price is the ratio of the two row counts. Instances that never reach their level inside the grid are censored
and counted, not dropped; the ratio is reported only over the instances that reach both.
"""
import argparse
import os
import warnings
import numpy as np
import pandas as pd

from analyze import topk
from certify import DELTA, certified

EFFICIENT = ["kernel_wls", "permutation", "covert_paired"]
CERT_ARM = "covert_unbiased"
BOOT = 2000


def level_rows(rows, arm):
    """Mean rows per (instance, level) of an arm, over its reruns."""
    return rows[:, arm].mean(axis=-1)


def first_level(share, threshold):
    """Index of the first level with share >= threshold, or -1 (censored) for each instance."""
    ok = share >= threshold
    first = np.argmax(ok, axis=1)
    return np.where(ok.any(axis=1), first, -1)


def analyse(path, k):
    z = np.load(path, allow_pickle=True)
    meta = str(z["meta"])
    arms = [str(a) for a in z["arms"]]
    if CERT_ARM not in arms:  # the arms2 cell has no covert_unbiased, so there is no certificate to price
        return []
    budgets = [int(b) for b in z["budgets"]]
    phi, se, rows, target = z["phi"], z["se"], z["rows"], z["target"]
    n, _, B, R, d = phi.shape
    cell = os.path.basename(path).replace(".npz", "")
    tk = np.array([topk(target[i], k) for i in range(n)])
    ci = arms.index(CERT_ARM)
    cert = np.zeros((n, B, R))
    for i in range(n):
        for b in range(B):
            for r in range(R):
                cert[i, b, r] = float(certified("se_bonf", phi[i, ci, b, r], se[i, ci, b, r], k, d, None))
    cert_level = first_level(cert.mean(axis=2), 0.5)
    rows_cert = level_rows(rows, ci)
    out = []
    for arm in EFFICIENT:
        if arm not in arms:
            continue
        ai = arms.index(arm)
        right = np.zeros((n, B))
        for i in range(n):
            for b in range(B):
                right[i, b] = np.mean([topk(phi[i, ai, b, r], k) == tk[i] for r in range(R)])
        eff_level = first_level(right, 1 - DELTA)
        rows_eff = level_rows(rows, ai)
        reached = eff_level >= 0
        # a certificate not reached inside the grid costs at least the largest level: a censored lower bound
        top = rows_cert[:, -1]
        cost_c = np.where(cert_level >= 0, rows_cert[np.arange(n), np.maximum(cert_level, 0)], top)
        cost_e = rows_eff[np.arange(n), np.maximum(eff_level, 0)]
        ratio = (cost_c / cost_e)[reached]
        censored = (cert_level < 0)[reached]
        rng = np.random.default_rng(0)
        boots = np.array([np.median(ratio[rng.integers(0, len(ratio), len(ratio))]) for _ in range(BOOT)])
        out.append(dict(cell=cell, k=k, efficient_arm=arm, n_instances=n, eff_reached=int(reached.sum()),
                        cert_censored=int(censored.sum()), cert_censored_share=censored.mean(),
                        median_rows_cert_reached=np.nanmedian(np.where(cert_level >= 0, cost_c, np.nan)),
                        median_rows_eff=np.median(cost_e[reached]),
                        median_ratio=np.median(ratio), ratio_lo=np.quantile(boots, 0.025),
                        ratio_hi=np.quantile(boots, 0.975),
                        q25_ratio=np.quantile(ratio, 0.25), q75_ratio=np.quantile(ratio, 0.75),
                        note="ratio is a lower bound where cert_censored (certificate not reached at the largest budget); "
                             "median is a lower bound when cert_censored_share > 0.5"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cells", nargs="+")
    ap.add_argument("--k", type=int, nargs="+", default=[3])
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    recs = []
    for path in args.cells:
        for k in args.k:
            recs += analyse(path, k)
    df = pd.DataFrame(recs)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    df.to_csv(args.out, index=False)
    print(df.round(2).to_string())


if __name__ == "__main__":
    main()

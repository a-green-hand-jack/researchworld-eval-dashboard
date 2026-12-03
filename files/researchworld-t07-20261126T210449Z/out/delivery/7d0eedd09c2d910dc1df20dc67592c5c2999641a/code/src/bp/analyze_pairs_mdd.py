"""K6: minimal detectable difference in pairwise ranking accuracy between a method and the random sample mean, per true-gap bin and budget.

The pairs are those of `pairwise_pairs.parquet` (R1 top-10% test models, all benchmarks pooled by pair, as `pairwise_by_gap.csv`). The paired difference
(accuracy of the method - accuracy of the random mean on the same pairs) is bootstrapped over organisations (a pair carries the weight count(org_i) * count(org_j)); SE = standard deviation of the replicates,
MDD(80% power, two-sided 5%) = 2.8 SE. The BINS are those of `analyze_pairs.py`. Pairs of one organisation with itself are kept.

usage: python -m bp.analyze_pairs_mdd TABLES_DIR
"""
import sys
import numpy as np
import pandas as pd
from .boot import FamBoot
from .analyze_pairs import BINS

if __name__ == "__main__":
    out = sys.argv[1]
    P = pd.read_parquet(f"{out}/pairwise_pairs.parquet")
    P = P[P.gap > 0].copy()
    P["bin"] = pd.cut(P.gap, BINS, right=False)
    fb = FamBoot(sorted(set(P.fam_i) | set(P.fam_j)), B=1000, seed=3)
    idx = {f: k for k, f in enumerate(fb.fams)}
    ref = P[P.method == "rand_mean"].set_index(["bench", "n", "i", "j"]).correct.rename("ref")
    rows = []
    for m in sorted(set(P.method) - {"rand_mean"}):
        Q = P[P.method == m].join(ref, on=["bench", "n", "i", "j"])
        Q["d"] = Q.correct - Q.ref
        for (n, bn), g in Q.groupby(["n", "bin"], observed=True):
            if len(g) < 10:
                continue
            w = fb.C[:, [idx[f] for f in g.fam_i]] * fb.C[:, [idx[f] for f in g.fam_j]]
            rep = (w @ g.d.values) / np.maximum(w.sum(1), 1e-12)
            se = rep.std(ddof=1)
            rows.append(dict(n=n, method=m, gap_bin=str(bn), pairs=len(g), acc_method=g.correct.mean(), acc_random_mean=g.ref.mean(), diff=g.d.mean(), diff_lo=np.percentile(rep, 2.5),
                             diff_hi=np.percentile(rep, 97.5), se=se, mdd_80pct_power=2.8 * se))
    pd.DataFrame(rows).to_csv(f"{out}/k6_pairwise_mdd.csv", index=False)
    print("k6 mdd done")

"""Incumbent control: price against each rule's own rivals (whole top-N board) versus against a common fixed incumbent set
(the K_inc best models under the board's mean rule, excluding the target).
   python code/incumbent.py <dataset> <N> <K targets> <K_inc> <clean 0|1> <out.csv>
For every target, rule and per-task boost budget B (points): breadth k* and depth in both versions."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, datasets
from run_grid import rules_for

BUDGETS = [0.05, 0.1, 0.2, 0.4]
RULES = ["min", "geo", "mean", "q25", "median", "q75", "borda", "plurality", "condorcet", "copeland"]

def one(X, t, rule, cap):
    try: k = I.breadth(X, t, rule, cap); d = I.depth(X, t, rule, cap)
    except I.SolverLimit: return np.nan, np.nan
    return (k if np.isfinite(k) else np.inf), (d if (d is not None and np.isfinite(d)) else np.inf)

def main(ds, N, K, Kinc, clean, out):
    N = None if N == "all" else int(N); K = int(K); Kinc = int(Kinc)
    df = datasets.load(ds, N, clean=clean == "1"); X = df.values; n, m = X.shape
    rules = {r: v for r, v in rules_for(m).items() if r in RULES}
    rows = []; t0 = time.time()
    for t in range(1, K + 1):
        inc = [i for i in range(n) if i != t][:Kinc]               # board is sorted by mean score: the K_inc best others
        Xc = X[[t] + inc]
        for rname, rule in rules.items():
            for B in BUDGETS:
                k1, d1 = one(X, t, rule, ("rel", B)); k2, d2 = one(Xc, 0, rule, ("rel", B))
                rows.append(dict(dataset=ds, N=n, m=m, target=df.index[t], rank_mean=t + 1, rule=rname, B=B, k_own=k1, depth_own=d1, k_common=k2, depth_common=d2))
        print("target", t, round(time.time() - t0), "s", flush=True)
        pd.DataFrame(rows).to_csv(out, index=False)

if __name__ == "__main__":
    main(*sys.argv[1:7])

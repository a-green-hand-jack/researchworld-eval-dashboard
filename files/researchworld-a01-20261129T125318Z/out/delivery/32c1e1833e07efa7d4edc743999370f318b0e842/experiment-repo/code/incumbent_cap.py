"""Incumbent control at a cap fixed by the whole board: price against each rule's own rivals (whole top-N board) versus a common
incumbent set (the K_inc best other models under the board's mean rule). The per-task cap vector is the same in both versions
(the best other score on each task over the whole board, cap ('top', 1)), so only the rivals differ.
   python code/incumbent_cap.py <dataset> <N> <K targets> <K_inc list, e.g. 5,10> <clean 0|1> <out.csv>
For every target, rule and K_inc: breadth k and depth (points) with own rivals and with the common incumbents."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, datasets
from run_grid import rules_for
from incumbent import RULES, one

def main(ds, N, K, Kincs, clean, out):
    N = None if N == "all" else int(N); K = int(K); Kincs = [int(k) for k in Kincs.split(",")]
    df = datasets.load(ds, N, clean=clean == "1"); X = df.values; n, m = X.shape
    rules = {r: v for r, v in rules_for(m).items() if r in RULES}
    rows = []; t0 = time.time()
    for t in range(1, K + 1):
        cvec = I.caps(X, t, ("top", 1)); cap = ("vec", cvec)
        for rname, rule in rules.items():
            k1, d1 = one(X, t, rule, cap)
            for Kinc in Kincs:
                inc = [i for i in range(n) if i != t][:Kinc]       # board is sorted by mean score: the K_inc best others
                k2, d2 = one(df.values[[t] + inc], 0, rule, cap)
                rows.append(dict(dataset=ds, N=n, m=m, target=df.index[t], rank_mean=t + 1, rule=rname, cap="top1", K_inc=Kinc,
                                 k_own=k1, depth_own=d1, k_common=k2, depth_common=d2))
        print("target", t, round(time.time() - t0), "s", flush=True)
        pd.DataFrame(rows).to_csv(out, index=False)

if __name__ == "__main__":
    main(*sys.argv[1:7])

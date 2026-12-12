"""G6 (sensitivity to the number of cross-fitting folds K): cal_iso with K in {2,5,10,20}, plus ppipp as reference, on shared data.
Output results/summary_G6.csv (coverage w/ Wilson CI, paired width ratio vs ppipp).  Usage: run_g6_folds.py [workers] [reps]"""
import os, sys, zlib
os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.path.insert(0, "/work/code")
import numpy as np, pandas as pd
from multiprocessing import Pool
import ppilib as P, sources as S
from analyze import wilson
SRC = ["synB_b2", "synG_c1", "galaxies@oc3", "gene_expression@exp", "housing_bal", "galaxies"]
KS = [2, 5, 10, 20]
def task(a):
    src, n, N, r0, r1 = a
    s = S.make_source(src); cell = f"G6|{src}|n={n}|N={N}"; rows = []
    for rep in range(r0, r1):
        rng = np.random.default_rng(np.random.SeedSequence([20261122, zlib.crc32(cell.encode()), rep]))
        Y, fL, fU = s.sample(rng, n, N)
        e0, s0, _ = P.ppipp(Y, fL, fU)
        row = [e0, s0]
        for K in KS:
            e, se, lam = P.cal_crossfit(Y, fL, fU, "iso", K, np.random.default_rng(rng.integers(2**63)))
            row += [e, se]
        rows.append(row)
    return src, n, N, np.array(rows), s.theta
if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 4; reps = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    tasks = [(s, n, 5000, r0, min(r0 + 100, reps)) for s in SRC for n in (100, 500) for r0 in range(0, reps, 100)]
    res = {}
    with Pool(workers) as p:
        for src, n, N, arr, th in p.imap_unordered(task, tasks):
            res.setdefault((src, n, N, th), []).append(arr)
    rows = []
    for (src, n, N, th), L in res.items():
        A = np.concatenate(L); ref_w = 2 * P.Z * A[:, 1]
        for j, name in enumerate(["ppipp"] + [f"cal_iso_K{K}" for K in KS]):
            e, se = A[:, 2 * j], A[:, 2 * j + 1]; k = int((np.abs(e - th) <= P.Z * se).sum()); R = len(e)
            lo, hi = wilson(k, R); lr = np.log(2 * P.Z * se / ref_w); sl = lr.std(ddof=1) / np.sqrt(R)
            rows.append(dict(source=src, n=n, N=N, method=name, R=R, coverage=k / R, cov_lo=lo, cov_hi=hi, ratio=np.exp(lr.mean()),
                             ratio_lo=np.exp(lr.mean() - 1.96 * sl), ratio_hi=np.exp(lr.mean() + 1.96 * sl)))
    pd.DataFrame(rows).sort_values(["source", "n", "method"]).to_csv("/work/results/summary_G6.csv", index=False)
    print("done")

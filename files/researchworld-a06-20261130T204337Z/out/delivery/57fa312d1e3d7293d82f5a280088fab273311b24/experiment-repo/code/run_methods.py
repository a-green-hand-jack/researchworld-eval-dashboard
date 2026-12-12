"""C4: reporting methods at equal item budget N on the real matrix.
No-reserve methods search and report on all N items; reserve methods (R1, Hyb, HybCF, R7th) use n = N - m search
items and a reserve of m = N/5 items.  Output: one row per (method, search, pool, N) with `summarise` fields.
usage: run_methods.py MATRIX.npz SPLIT OUT.csv [REPS] [PROCS] [SHARD i/m]"""
import os, sys, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "/hutian/repo/code")
from replay import *
from pools import *
from data import load_split, shard_tasks

NS = [int(x) for x in os.environ.get("NS", "50,100,200").split(",")]
KS = [int(x) for x in os.environ.get("KS", "5,10,20,40").split(",")]
SEARCHES = os.environ.get("SEARCHES", "random,sh").split(",")
BOOT = int(os.environ.get("BOOT", 200))      # bootstrap size B (PROTOCOL: 200 unless the dev22 check moves it)
NO_RES = ["R0", "R2", "R2c", "R3", "R3m", "R4cck", "R4cf", "R4cp", "R5", "R6c", "R6h", "R7lad"]
RES = ["R1", "R3", "R4cf", "Hyb", "HybCF", "R7th"]
RES_ONLY = ["R1", "Hyb", "HybCF", "R7th"]
if "NO_RES" in os.environ:                  # a supplementary run of chosen methods (run with the same cells and seeds), e.g. NO_RES=R0,R5,R5p RES=R0 RES_ONLY=
    NO_RES = os.environ["NO_RES"].split(",")
    RES = os.environ.get("RES", "R0").split(",")
    RES_ONLY = [x for x in os.environ.get("RES_ONLY", "").split(",") if x]
Y = None
COLS = None
SPLIT = None


def init(path, split):
    global Y, COLS, SPLIT
    SPLIT = split
    Y, COLS = load_split(path, split)


def run_set(Ysub, n, m, search, reps, rng, methods):
    outs, metas = [], []
    for r in range(reps):
        o, mt = replicate(Ysub, n, m, search, rng, B=BOOT, methods=methods)
        outs.append(o); metas.append(mt)
    batch_R6(metas, outs)
    return outs, metas


def cell(args):
    regime, pid, idx, N, search, reps, seed = args
    rng = np.random.default_rng(np.random.SeedSequence([seed, len(idx), int(idx.sum()), N, SEARCHES.index(search)]))
    Ysub = Y[:, idx]
    sig = pool_sigma_theta(Y, idx)
    m = int(round(N / 5))
    rows = []
    o1, m1 = run_set(Ysub, N, 0, search, reps, rng, NO_RES)
    o2, m2 = run_set(Ysub, N - m, m, search, reps, rng, RES)
    for sets, names in (((o1, m1, N, 0), NO_RES), ((o2, m2, N - m, m), RES_ONLY)):
        o, mt, n_s, m_s = sets
        for meth in names:
            d = summarise(o, mt, meth)
            if d is None:
                continue
            d.update(split=SPLIT, synthetic=0, method=meth, search=search, regime=regime, pool=f"K{len(idx)}-{regime}{pid}", K=len(idx), N=N, n_search=n_s, cfg_idx=" ".join(str(COLS[i]) for i in idx), full_grid=int(len(idx) == Y.shape[1]),
                     m_reserve=m_s, sigma_theta=sig, Keff=float(np.mean([x["keff"] for x in mt])),
                     G_pred=float(np.mean([x["G_pred"] for x in mt])), G0=float(np.mean([x["Shat"] - x["theta_T"] for x in mt])))
            rows.append(d)
    return rows


if __name__ == "__main__":
    path, split, out = sys.argv[1], sys.argv[2], sys.argv[3]
    reps = int(sys.argv[4]) if len(sys.argv) > 4 else 300
    procs = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    init(path, split)
    tasks = []
    for K in KS:
        if K > Y.shape[1]: continue
        for regime, pid, idx in make_pools(Y, K, n_random=4, n_mixed=2, n_strong=2):
            for N in NS:
                for s in SEARCHES:
                    tasks.append((regime, pid, idx, N, s, reps, 0))
    tasks = shard_tasks(tasks, sys.argv[6] if len(sys.argv) > 6 else "")
    print(len(tasks), "cells", flush=True)
    res = []
    with Pool(procs, initializer=init, initargs=(path, split)) as P:
        for i, r in enumerate(P.imap_unordered(cell, tasks)):
            res += r
            if i % 10 == 0:
                print(i, flush=True)
                pd.DataFrame(res).to_csv(out, index=False)
    pd.DataFrame(res).to_csv(out, index=False)
    print("done")

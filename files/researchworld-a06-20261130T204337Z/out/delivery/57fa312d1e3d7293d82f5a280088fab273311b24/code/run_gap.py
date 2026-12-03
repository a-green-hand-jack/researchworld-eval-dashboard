"""C2 (+C1 real part): gap G = reported - fresh accuracy for random search and successive halving on the real
matrix, over n, K and independent pools of configurations.   usage: run_gap.py MATRIX.npz SPLIT OUT_PREFIX [REPS] [PROCS] [SHARD i/m]   (SPLIT = dev | confirm)"""
import sys, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "/hutian/repo/code")
from replay import *
from pools import *
from data import load_split, shard_tasks

NS = [30, 50, 100, 200, 300]
KS = [2, 5, 10, 20, 40]
SEARCHES = ["random", "sh"]
Y = None
COLS = None
SPLIT = None


def init(path, split):
    global Y, COLS, SPLIT
    SPLIT = split
    Y, COLS = load_split(path, split)


def cell(args):
    regime, pid, idx, n, search, reps, seed = args
    P = Y.shape[0]
    rng = np.random.default_rng(np.random.SeedSequence([seed, len(idx), int(idx.sum()), n, SEARCHES.index(search)]))
    Ysub = Y[:, idx]
    G, Gp, Gpp, Gt, Gts, Sh, Th, Ke, Kp = [], [], [], [], [], [], [], [], []
    for r in range(reps):
        perm = rng.permutation(P)
        S, T = perm[:n], perm[n:]
        YS = Ysub[S]
        c = SEARCH[search](YS, rng)
        th = Ysub[T][:, c].mean()
        lp = log_predictor(YS, 100, rng)
        G.append(YS[:, c].mean() - th); Gp.append(lp["G_pred"]); Sh.append(YS[:, c].mean()); Th.append(th); Ke.append(lp["keff"])
        Gpp.append(lp["G_pred_pr"]); Kp.append(lp["keff_pr"]); Gt.append(lp["G_triv"]); Gts.append(lp["G_triv_shr"])
    G, Gp = np.array(G), np.array(Gp)
    se = G.std(ddof=1) / np.sqrt(reps)
    vT = float(np.mean(np.array(Th) * (1 - np.array(Th))) / (P - n))
    return dict(search=search, regime=regime, pool=f"K{len(idx)}-{regime}{pid}", n=n, K=len(idx),
                G_mean=G.mean(), G_lo=G.mean() - Z975 * se, G_hi=G.mean() + Z975 * se, G_sd=G.std(ddof=1),
                Ghat_mean=float(np.mean(Sh)), theta_mean=float(np.mean(Th)), sigma_theta=pool_sigma_theta(Y, idx),
                Keff=float(np.mean(Ke)), Keff_pr=float(np.mean(Kp)), G_pred=Gp.mean(), G_pred_pr=float(np.mean(Gpp)), G_triv=float(np.mean(Gt)), G_triv_shr=float(np.mean(Gts)),
                Ghat_se=float(np.std(Sh, ddof=1) / np.sqrt(reps)), theta_se=float(np.std(Th, ddof=1) / np.sqrt(reps)), G_pred_sd=Gp.std(ddof=1), truth_se=np.sqrt(vT), n_rep=reps,
                source="real", split=SPLIT, synthetic=0, full_grid=int(len(idx) == Y.shape[1]), cfg_idx=" ".join(str(COLS[i]) for i in idx))


if __name__ == "__main__":
    path, split, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
    reps = int(sys.argv[4]) if len(sys.argv) > 4 else 500
    procs = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    init(path, split)
    tasks = []
    for K in KS:
        if K > Y.shape[1]: continue
        for regime, pid, idx in make_pools(Y, K):
            for n in NS:
                for s in SEARCHES:
                    tasks.append((regime, pid, idx, n, s, reps, 0))
    tasks = shard_tasks(tasks, sys.argv[6] if len(sys.argv) > 6 else "")
    print(len(tasks), "cells", flush=True)
    with Pool(procs, initializer=init, initargs=(path, split)) as P:
        res = []
        for i, r in enumerate(P.imap_unordered(cell, tasks, chunksize=2)):
            res.append(r)
            if i % 50 == 0: print(i, flush=True)
    df = pd.DataFrame(res)
    df.to_csv(prefix + "gap.csv", index=False)
    print("done")

"""C1 on synthetic matrices with known truth: measured gap vs the log-only prediction.
usage: run_synth_gap.py OUT.csv [REPS] [PROCS]"""
import sys, itertools, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "/hutian/repo/code")
from replay import *
from synth import *

KS = [2, 5, 10, 20, 40, 80]
SDS = [0.0, 0.01, 0.02, 0.04, 0.08]
NS = [30, 50, 100, 200, 300]
WS = [0.0, 1.0]          # candidate-specific item effect: 0 = outcomes strongly correlated across configs
SEARCHES = ["random", "sh"]
POOLS = 3
MU, B_SHARED = 0.30, 1.5


def cell(args):
    (K, sd, w, pool), seed, reps = args
    ss = np.random.SeedSequence([seed, K, int(sd * 1000), int(w * 10), pool])
    rng = np.random.default_rng(ss)
    mod = make_pool_model(K, MU, sd, b=B_SHARED, w=w, rng=rng)
    th = mod.theta()
    rows = []
    for n in NS:
        for search in SEARCHES:
            G, GP, GPP, KE, KP, TH = [], [], [], [], [], []
            for r in range(reps):
                YS = mod.draw(n, rng)
                c = SEARCH[search](YS, rng)
                lp = log_predictor(YS, 100, rng)
                G.append(YS[:, c].mean() - th[c]); GP.append(lp["G_pred"]); GPP.append(lp["G_pred_pr"]); KP.append(lp["keff_pr"]); KE.append(lp["keff"]); TH.append(th[c])
            G, GP = np.array(G), np.array(GP)
            rows.append(dict(source="synthetic", pool=f"K{K}-sd{sd}-w{w}-p{pool}", search=search, n=n, K=K, w=w,
                             sigma_theta=float(th.std(ddof=1)) if K > 1 else 0.0, G_meas=G.mean(),
                             G_lo=G.mean() - Z975 * G.std(ddof=1) / np.sqrt(reps), G_hi=G.mean() + Z975 * G.std(ddof=1) / np.sqrt(reps),
                             G_pred=GP.mean(), G_pred_sd=GP.std(ddof=1), Keff=float(np.mean(KE)), Keff_pr=float(np.mean(KP)), G_pred_pr=float(np.mean(GPP)), split="generic", synthetic=1, theta_sel=float(np.mean(TH)), n_rep=reps))
    return rows


if __name__ == "__main__":
    out = sys.argv[1]; reps = int(sys.argv[2]) if len(sys.argv) > 2 else 300
    procs = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    tasks = [((K, sd, w, p), 0, reps) for K in KS for sd in SDS for w in WS for p in range(POOLS)]
    with Pool(procs) as P:
        res = []
        for i, r in enumerate(P.imap_unordered(cell, tasks)):
            res += r
            if i % 20 == 0: print(i, len(tasks), flush=True)
    pd.DataFrame(res).to_csv(out, index=False)

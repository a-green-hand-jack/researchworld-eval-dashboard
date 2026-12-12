"""Post-freeze supplement (review 7, issue #8 item 0): an adaptive, path-dependent search on the cached matrix.
Coordinate ascent / hill-climb over the factorial structure of the grid: a configuration is (instruction, format, demonstration set);
random start, evaluate the one-factor neighbours (configurations of the pool that differ from the current one in exactly one factor), move to
the best neighbour if it beats the current one on the search items (ties stop), stop at a local optimum or when `K` configurations have been
evaluated; the reported winner is the best configuration evaluated.  The same search items are used at every step.
Pool: the confirmation configurations of the natural grid (ids < 60, 40 of 60; the widening block is not a factor combination and is left out):
the 40 and six random sub-pools of 30 of them (the pool graph = Hamming-1 neighbours inside the pool).  `K` is the evaluation budget (5, 10, 20).
Reporting methods see only the evaluated configurations as the log (K_eff, max-t, R5/R5p/R6/Ladder are computed on the visited columns, `replay.analyse`);
R3/R3m/R2 re-run the search on the full matrix.  R7th (Thresholdout) is not defined without an oracle interface and is not run.
Same estimand, items, replicates, grid of N as run_methods.py; output rows are those of run_methods.py with search = "cd".
usage: run_adaptive.py MATRIX.npz OUT.csv [REPS] [PROCS] [SHARD i/m]"""
import os, sys, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "/hutian/repo/code")
os.environ["WIDE"] = "1"
from replay import *
from pools import pool_sigma_theta
from data import load_split, shard_tasks
from configs import config_list

NS = [int(x) for x in os.environ.get("NS", "50,100,200").split(",")]
KS = [int(x) for x in os.environ.get("KS", "5,10,20").split(",")]
BOOT = int(os.environ.get("BOOT", 200))
NO_RES = ["R0", "R2", "R2c", "R3", "R3m", "R4cck", "R4cf", "R4cp", "R5", "R5p", "R6c", "R6h", "R7lad"]
RES = ["R1", "R3", "R4cf", "Hyb", "HybCF"]
RES_ONLY = ["R1", "Hyb", "HybCF"]
Y = COLS = COORD = None


def init(path):
    global Y, COLS, COORD
    Yall, cols = load_split(path, "confirm")
    keep = np.where(cols < 60)[0]
    Y, COLS = Yall[:, keep], cols[keep]
    cl = config_list()
    COORD = np.array([[cl[c]["instr"], cl[c]["fmt"], cl[c]["demo"]] for c in COLS])


def make_search(idx, budget):
    """Coordinate ascent on the sub-pool idx (column indices of Y); the returned callable takes the (n, P) sub-pool matrix."""
    co = COORD[idx]
    P = len(idx)
    adj = [np.where((co != co[i]).sum(1) == 1)[0] for i in range(P)]

    def search(Ysub, rng):
        X = Ysub.mean(0)  # abstracts the evaluation; only the visited columns are used by the algorithm below
        cur = int(rng.integers(P))
        visited, seen = [cur], {cur}
        while len(visited) < budget:
            new = [j for j in adj[cur] if j not in seen]
            if new:
                new = [int(j) for j in rng.permutation(new)[:budget - len(visited)]]
                visited += new
                seen.update(new)
            cand = [j for j in adj[cur] if j in seen]
            if not cand:
                break
            b = cand[argmax_rand(X[cand], rng)]
            if X[b] > X[cur]:
                cur = b
            else:
                break
        search.last_visited = list(visited)
        return int(visited[argmax_rand(X[visited], rng)])
    search.last_visited = None
    return search, float(np.mean([len(a) for a in adj]))


def run_set(Ysub, n, m, search, reps, rng, methods):
    outs, metas = [], []
    for r in range(reps):
        o, mt = replicate(Ysub, n, m, search, rng, B=BOOT, methods=methods)
        outs.append(o); metas.append(mt)
    batch_R6(metas, outs)
    return outs, metas


def cell(args):
    pid, idx, K, N, reps, seed = args
    rng = np.random.default_rng(np.random.SeedSequence([seed, len(idx), int(idx.sum()), K, N, 9]))
    Ysub = Y[:, idx]
    search, deg = make_search(idx, K)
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
            emk = float(np.mean([emax_iid(x["nvis"]) * x["s"] for x in mt]))
            d.update(split="confirm", synthetic=0, method=meth, search="cd", regime="random", pool=f"K{K}-cd{pid}", K=K, N=N, n_search=n_s,
                     cfg_idx=" ".join(str(COLS[i]) for i in idx), full_grid=int(len(idx) == Y.shape[1]), m_reserve=m_s, sigma_theta=sig,
                     Keff=float(np.mean([x["keff"] for x in mt])), G_pred=float(np.mean([x["G_pred"] for x in mt])),
                     G0=float(np.mean([x["Shat"] - x["theta_T"] for x in mt])), K_visited=float(np.mean([x["nvis"] for x in mt])),
                     G_triv_visited=emk, pool_size=len(idx), mean_degree=deg)
            rows.append(d)
    return rows


if __name__ == "__main__":
    path, out = sys.argv[1], sys.argv[2]
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 600
    procs = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    init(path)
    prng = np.random.default_rng([0, 30])
    pools = [(0, np.arange(Y.shape[1]))] + [(i + 1, np.sort(prng.choice(Y.shape[1], 30, replace=False))) for i in range(6)]
    tasks = [(pid, idx, K, N, reps, 0) for pid, idx in pools for K in KS for N in NS]
    tasks = shard_tasks(tasks, sys.argv[5] if len(sys.argv) > 5 else "")
    print(len(tasks), "cells", flush=True)
    res = []
    with Pool(procs, initializer=init, initargs=(path,)) as P:
        for i, r in enumerate(P.imap_unordered(cell, tasks)):
            res += r
            if i % 5 == 0:
                print(i, flush=True)
                pd.DataFrame(res).to_csv(out, index=False)
    pd.DataFrame(res).to_csv(out, index=False)
    print("done")

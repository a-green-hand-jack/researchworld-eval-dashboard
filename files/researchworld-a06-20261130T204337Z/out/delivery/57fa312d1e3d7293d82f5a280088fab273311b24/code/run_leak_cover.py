"""Review 6 item 1 (positive control with leakage): coverage of the reporting methods when the configuration's
demonstrations are drawn from the search items.
Data: the 300 leakage items (pool items 400-699) scored under I0-F0-{none,D1,A3,B5,E8} (k = 0,1,3,5,8 validation demos): `base` (the clean
configuration) and `leak` (the same configuration with the query item itself as one more demonstration, results/raw/leakage_*.npz).
Replicate: draw n search items S (and a reserve M of m items, disjoint from S and from the demonstrations); truth items T = the other leakage items,
scored clean.  A configuration with k demos takes k random items of S as its demonstrations (bootstrapped few-shot optimisers), and the search score of those
items is the `leak` score; every other search score, the reserve and the truth items are clean.  The methods then see only the (leaked) search matrix.
pool5:  the five configurations are the pool (random search, K = 5); the selection may pick the leaked E8 configuration.
E8only: a single configuration (E8), no selection: isolates the leak (R3's optimism is then ~0).
Both with the same estimand as C4: accuracy of the selected configuration on fresh clean items.
usage: run_leak_cover.py MATRIX.npz OUT.csv [REPS] [PROCS]"""
import sys, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "/hutian/repo/code")
from replay import *
from configs import config_list, N_DEV_ITEMS

NAMES = ["I0-F0-none", "I0-F0-D1", "I0-F0-A3", "I0-F0-B5", "I0-F0-E8"]
KDEMO = np.array([0, 1, 3, 5, 8])
NO_RES = ["R0", "R3", "R3m", "R4cf", "R4cck"]
RES = ["R3", "R4cf", "R1", "Hyb", "HybCF"]
RES_ONLY = ["R1", "Hyb", "HybCF"]
BASE = LEAK = CLEAN = None


def load(mat):
    gid = [[c["name"] for c in config_list()].index(n) for n in NAMES]
    base, leak = [], []
    for n in NAMES:
        z = np.load(f"/hutian/repo/results/raw/leakage_{n}.npz", allow_pickle=True)
        nopt, gold = z["nopt"], z["gold"]
        for arr, key in ((base, "base"), (leak, "leak")):
            lg = z[key].copy()
            lg[np.arange(10)[None, :] >= nopt[:, None]] = -np.inf
            arr.append((lg.argmax(1) == gold).astype(np.uint8))
    base, leak = np.array(base).T, np.array(leak).T                      # (300, 5)
    Y = np.load(mat)["correct"][N_DEV_ITEMS:N_DEV_ITEMS + 300][:, gid]
    return base, leak, Y


def init(mat):
    global BASE, LEAK, CLEAN
    BASE, LEAK, CLEAN = load(mat)


def cell(args):
    variant, N, m, reps, seed = args
    cols = np.arange(5) if variant == "pool5" else np.array([4])
    rng = np.random.default_rng(np.random.SeedSequence([seed, len(cols), N, m]))
    n = N - m
    outs, metas = [], []
    for _ in range(reps):
        perm = rng.permutation(300)
        S, M, T = perm[:n], perm[n:n + m], perm[n + m:]
        YS = BASE[S][:, cols].copy()
        for j, c in enumerate(cols):
            k = KDEMO[c]
            if k:
                d = rng.choice(n, k, replace=False)
                YS[d, j] = LEAK[S[d], c]
        YM = BASE[M][:, cols]
        YT = BASE[T][:, cols]

        def theta_fn(j, YT=YT):
            t = YT[:, j].mean()
            return float(t), float(t * (1 - t) / len(T))
        o, mt = analyse(YS, YM, "random", rng, theta_fn, B=200, methods=(NO_RES if m == 0 else RES))
        outs.append(o); metas.append(mt)
    rows = []
    for meth in (NO_RES if m == 0 else RES_ONLY):
        d = summarise(outs, metas, meth)
        d.update(variant=variant, method=meth, N=N, n_search=n, m_reserve=m, K=len(cols), leak_k=int(KDEMO[cols].max()),
                 share_E8=float(np.mean([x["c"] == len(cols) - 1 for x in metas])), clean_sel_theta=float(np.mean([x["theta_T"] for x in metas])))
        rows.append(d)
    return rows


if __name__ == "__main__":
    mat, out = sys.argv[1], sys.argv[2]
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
    procs = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    init(mat)
    tasks = []
    for variant in ("pool5", "E8only"):
        for N in (50, 100, 200):
            for m in (0, round(N / 5), round(0.3 * N)):
                tasks.append((variant, N, m, reps, 0))
    res = []
    with Pool(procs, initializer=init, initargs=(mat,)) as P:
        for i, r in enumerate(P.imap_unordered(cell, tasks)):
            res += r
            print(i, flush=True)
    pd.DataFrame(res).to_csv(out, index=False)
    print("done")

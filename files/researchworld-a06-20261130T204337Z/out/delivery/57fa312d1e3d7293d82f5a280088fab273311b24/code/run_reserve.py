"""C5: reserve (held-out) items.  At a fixed item budget N, a fraction f = m/N is held back: the search uses n = N - m
items.  Reports at each f: R1 (reserve only), Hyb (R3 correction on S combined with the reserve, weight n/(n+m)), HybCF,
and, as the no-reserve comparison on the same n, R3 and R4cf; f = 0 is the no-reserve case on all N items (R0, R3, R4cf).
theta_chat_loss = E theta(c_hat | f = 0) - E theta(c_hat | f) is the price of searching on fewer items.
usage: run_reserve.py MATRIX.npz SPLIT OUT.csv [REPS] [PROCS] [SHARD i/m]"""
import sys, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "/hutian/repo/code")
from replay import *
from pools import *
from data import load_split, shard_tasks

NS = [100, 200]
KS = [10, 20, 40]
FRACS = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
SEARCHES = ["random", "sh"]
METH0 = ["R0", "R3", "R4cf"]
METH = ["R1", "Hyb", "HybCF", "R3", "R4cf"]
Y = COLS = SPLIT = None


def init(path, split):
    global Y, COLS, SPLIT
    SPLIT = split
    Y, COLS = load_split(path, split)


def cell(args):
    regime, pid, idx, N, search, reps, seed = args
    rng = np.random.default_rng(np.random.SeedSequence([seed, 5, len(idx), int(idx.sum()), N, SEARCHES.index(search)]))
    Ysub = Y[:, idx]
    sig = pool_sigma_theta(Y, idx)
    rows, base = [], {}
    for f in FRACS:
        m = int(round(f * N)); n = N - m
        outs, metas = [], []
        for r in range(reps):
            o, mt = replicate(Ysub, n, m, search, rng, B=200, methods=METH0 if m == 0 else METH)
            outs.append(o); metas.append(mt)
        for meth in (METH0 if m == 0 else METH):
            d = summarise(outs, metas, meth)
            d.update(split=SPLIT, synthetic=0, method=meth, search=search, regime=regime, pool=f"K{len(idx)}-{regime}{pid}",
                     K=len(idx), N=N, n_search=n, m_reserve=m, frac=f, sigma_theta=sig,
                     cfg_idx=" ".join(str(COLS[i]) for i in idx), full_grid=int(len(idx) == Y.shape[1]))
            rows.append(d)
        base[f] = (np.mean([mt["theta_T"] for mt in metas]), np.std([mt["theta_T"] for mt in metas], ddof=1) / np.sqrt(reps))
    for d in rows:  # price of the smaller search set, same replicate count
        t0, s0 = base[0.0]; t1, s1 = base[d["frac"]]
        d["theta_chat_loss"] = float(t0 - t1)
        se = float(np.hypot(s0, s1)) if d["frac"] > 0 else 0.0
        d["theta_chat_loss_lo"], d["theta_chat_loss_hi"] = d["theta_chat_loss"] - Z975 * se, d["theta_chat_loss"] + Z975 * se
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
                print(i, flush=True); pd.DataFrame(res).to_csv(out, index=False)
    pd.DataFrame(res).to_csv(out, index=False)
    print("done")

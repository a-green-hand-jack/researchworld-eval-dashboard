"""C6 shift: the gap when the search items and the fresh items come from different parts of the benchmark.
Items are split by MMLU-Pro category into STEM (math, physics, chemistry, engineering, computer science, biology) and the
rest.  Search on n items of the source group, truth = accuracy of the selected configuration on *all* target-group items
(`shift`), against the in-distribution gap (search on n items of the source group, truth on the remaining source items)
(`same`).  Confirmation configurations, confirmation items; random sub-grids.
usage: run_shift.py MATRIX.npz OUT.csv [REPS] [PROCS]"""
import sys, json, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "/hutian/repo/code")
from replay import *
from pools import *
from data import load_split
from configs import N_DEV_ITEMS

STEM = {"math", "physics", "chemistry", "engineering", "computer science", "biology"}
NS = [50, 100, 200]
KS = [10, 20, 40]
Y = COLS = GRP = None


def init(path, split):
    global Y, COLS, GRP
    Y, COLS = load_split(path, split)
    cat = np.load(path, allow_pickle=True)["category"][N_DEV_ITEMS:]
    GRP = np.array([c in STEM for c in cat])


def cell(args):
    regime, pid, idx, n, search, direction, reps, seed = args
    src = GRP if direction == "STEM->rest" else ~GRP
    rng = np.random.default_rng(np.random.SeedSequence([seed, 9, len(idx), int(idx.sum()), n, SEARCH_NAMES.index(search), int(direction[0] == "S")]))
    Ys = Y[:, idx]
    isrc, itgt = np.where(src)[0], np.where(~src)[0]
    rows = {"same": [], "shift": []}
    for r in range(reps):
        S = rng.choice(isrc, n, replace=False)
        c = SEARCH[search](Ys[S], rng)
        shat = Ys[S][:, c].mean()
        rest = np.setdiff1d(isrc, S)
        rows["same"].append((shat, Ys[rest][:, c].mean(), Ys[:, c][rest].var() / len(rest)))
        rows["shift"].append((shat, Ys[itgt][:, c].mean(), Ys[:, c][itgt].var() / len(itgt)))
    out = []
    for kind, a in rows.items():
        a = np.array(a); G = a[:, 0] - a[:, 1]
        se = G.std(ddof=1) / np.sqrt(reps)
        out.append(dict(split="confirm", synthetic=0, search=search, regime=regime, pool=f"K{len(idx)}-{regime}{pid}", n=n, K=len(idx),
                        direction=direction, kind=kind, n_source=len(isrc), n_target=len(itgt), G_mean=G.mean(), G_lo=G.mean() - Z975 * se,
                        G_hi=G.mean() + Z975 * se, Shat_mean=a[:, 0].mean(), theta_mean=a[:, 1].mean(), truth_se=float(np.sqrt(a[:, 2].mean())),
                        sigma_theta=pool_sigma_theta(Y, idx), n_rep=reps))
    return out


SEARCH_NAMES = ["random", "sh"]

if __name__ == "__main__":
    path, out = sys.argv[1], sys.argv[2]
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 400
    procs = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    init(path, "confirm")
    tasks = []
    for K in KS:
        for regime, pid, idx in make_pools(Y, K, n_random=6, n_mixed=0, n_strong=0)[:6 if K < 40 else 1]:
            for n in NS:
                for s in SEARCH_NAMES:
                    for dr in ("STEM->rest", "rest->STEM"):
                        tasks.append((regime, pid, idx, n, s, dr, reps, 0))
    print(len(tasks), "cells", flush=True)
    res = []
    with Pool(procs, initializer=init, initargs=(path, "confirm")) as P:
        for r in P.imap_unordered(cell, tasks):
            res += r
    pd.DataFrame(res).to_csv(out, index=False)
    print("done")

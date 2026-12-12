"""Aggregator ablation (appendix): F1 k* under BT (ties half), BT without tie votes, and win-rate, on a subset of the main boards.
usage: run_aggregators.py [ncpu] -> results/raw/aggregators.csv.gz"""
import os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/hutian/repo")
import numpy as np, pandas as pd
from multiprocessing import Pool
from lbstab import replicates as R, aggregators as A

SEED0 = 20261130
POOL = None
SEASONS = None
KINDS = ("BT", "BT-noties", "winrate")


def init():
    global POOL, SEASONS
    POOL = R.ArenaPool(30)
    SEASONS = R.nba_seasons(20)


def run_task(task):
    group, meta = task
    seed = SEED0 + 5000 + meta.get("rep", 0) + 1000 * meta.get("sid", 0)
    if group == "arena_full":
        ds = POOL.ds if meta["which"] == "full" else R.ArenaPool.folds(POOL, 10, SEED0)[meta["rep"]]
        label = "human"
    elif group == "arena_grid":
        ds = POOL.grid_replicate(meta["m"], meta["n"], seed)
        label = "human"
    elif group == "mt":
        h, g = R.mt_boards(seed, meta.get("n_keep"))
        ds = h if meta["label"] == "human" else g
        label = meta["label"]
    else:
        ds = SEASONS[meta["year"]]
        label = "outcome"
    if ds is None:
        return []
    out = []
    for kind in KINDS:
        for r in A.f1_rows(ds, kind, B=100, seed=seed):
            out.append({**r, "group": meta["group"], "label": label, "design": group, "rep": meta.get("rep", 0)})
    return out


def tasks():
    T = [("arena_full", dict(sid=1, rep=0, which="full", group="full"))]
    T += [("arena_full", dict(sid=1, rep=r, which="fold", group="fold10")) for r in range(10)]
    for ci, (m, n) in enumerate([(12, 2400), (30, 2400), (30, 12000)]):
        T += [("arena_grid", dict(sid=10 + ci, rep=r, m=m, n=n, group=f"m{m}n{n}")) for r in range(20)]
    for lab in ("human", "gpt4"):
        T += [("mt", dict(sid=32, rep=r, n_keep=None, label=lab, group="keys-full")) for r in range(40)]
    T += [("nba", dict(sid=40, rep=y, year=y, group="season")) for y in range(1977, 2016)]
    return T


if __name__ == "__main__":
    ncpu = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    T = tasks(); t0 = time.time(); res = []
    with Pool(ncpu, initializer=init) as p:
        for i, r in enumerate(p.imap_unordered(run_task, T)):
            res += r
            if i % 10 == 0: print(f"{i+1}/{len(T)} {time.time()-t0:.0f}s", flush=True)
    df = pd.DataFrame(res).copy()
    df.to_csv("/hutian/repo/results/raw/aggregators.csv.gz", index=False)
    print(df.groupby(["design", "aggregator", "arm"])[["k_over_n", "z_boot", "k_over_pred"]].median().round(3))
    print("done", time.time() - t0)

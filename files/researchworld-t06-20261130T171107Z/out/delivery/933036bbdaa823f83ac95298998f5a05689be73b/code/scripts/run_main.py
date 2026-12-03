"""Main experiment: per-leaderboard analysis over the replicate sets of each design.
usage: run_main.py {arena_full|arena_grid|mt|nba} [ncpu]   -> results/raw/main_<name>_{search,pairs,boards,split}.csv.gz"""
import os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/hutian/repo")
import numpy as np, pandas as pd
from multiprocessing import Pool
from lbstab import replicates as R, analysis

OUT = "/hutian/repo/results"
SEED0 = 20261130
POOL = None
TWIN = False
KSPREAD = False
EXTRA = False


def init():
    global POOL
    if NAME in ("arena_full", "arena_grid"):
        POOL = R.ArenaPool(30)


def run_task(task):
    kind, meta = task
    seed = SEED0 + 1000 * meta.get("sid", 0) + meta.get("rep", 0)
    if kind == "arena_full":
        ds = POOL.ds if meta["which"] == "full" else R.ArenaPool.folds(POOL, 10, SEED0)[meta["rep"]]
        ds.name = f"arena-{meta['which']}"
        boards = [(ds, dict(meta, label="human"))]
    elif kind == "arena_grid":
        ds = POOL.grid_replicate(meta["m"], meta["n"], seed)
        if ds is None:
            return []
        boards = [(ds, dict(meta, label="human"))]
    elif kind == "mt":
        if meta["which"] == "keys":
            h, g = R.mt_boards(seed, meta.get("n_keep"))
            boards = [(h, dict(meta, label="human")), (g, dict(meta, label="gpt4"))]
        elif meta["which"] == "all":
            boards = [(R.mt_full_human(), dict(meta, label="human"))]
        else:
            boards = [(R.mt_full_human(meta["which"]), dict(meta, label="human"))]
    elif kind == "nba":
        ds = SEASONS[meta["year"]]
        boards = [(ds, dict(meta, label="outcome"))]
    out = []
    for ds, mt in boards:
        if TWIN:
            ds = R.twin(ds, np.random.default_rng(seed + 99))
            mt = dict(mt, label=mt["label"] + "-twin")
        if EXTRA:
            rows, board = analysis.extra_facts(ds, seed)
            out.append((mt, rows, [], board, []))
            continue
        if KSPREAD:
            out.append((mt, kspread(ds, seed), [], {}, []))
            continue
        rows, prow, board = analysis.analyze(ds, seed, n_boot=200, n_rand=100, n_rig=5, ls_fits=600, unit_arm=True)
        split = analysis.split_half(ds, seed, 100)
        out.append((mt, rows, prow, board, split))
    return out


def kspread(ds, seed, K=50):
    """k* as a statistic: F1-min k* (greedy, three vote-level arms) on K cluster-bootstrap resamples of the board."""
    rng = np.random.default_rng(seed + 31)
    ks = {a: [] for a in ("RM", "FL", "INS")}; zs = []
    for _ in range(K):
        r, _, _ = R.resampled(ds, rng)
        rows, _, b = analysis.analyze(r, seed, n_boot=0, n_rand=0, n_rig=0, arms=("RM", "FL", "INS"), ls=False)
        for a in ks:
            c = [x["k_greedy"] for x in rows if x["arm"] == a and x["k_greedy"] == x["k_greedy"]]
            ks[a].append(min(c) if c else np.nan)
        zs.append(b["zgap1"])
    out = []
    for a, v in ks.items():
        v = np.array(v, float)
        out.append(dict(arm=a, K=K, kb_lo=np.nanpercentile(v, 2.5), kb_med=np.nanpercentile(v, 50), kb_hi=np.nanpercentile(v, 97.5), kb_mean=np.nanmean(v),
                        zgap1_lo=np.percentile(zs, 2.5), zgap1_med=np.percentile(zs, 50), zgap1_hi=np.percentile(zs, 97.5)))
    return out


def tasks_for(name):
    T = []
    if name == "arena_full":
        T.append(("arena_full", dict(sid=1, rep=0, which="full", group="full")))
        T += [("arena_full", dict(sid=1, rep=r, which="fold", group="fold10")) for r in range(10)]
    elif name == "arena_grid":
        cells = [(6, 500), (6, 1000), (12, 1200), (12, 2400), (12, 5000), (30, 1200), (30, 2400), (30, 6000), (30, 12000)]
        for ci, (m, n) in enumerate(cells):
            T += [("arena_grid", dict(sid=10 + ci, rep=r, m=m, n=n, group=f"m{m}n{n}")) for r in range(40)]
    elif name == "mt":
        T.append(("mt", dict(sid=30, rep=0, which="all", group="all")))
        for cat in R.MT_CATEGORIES:
            T.append(("mt", dict(sid=31, rep=0, which=cat, group="category")))
        T += [("mt", dict(sid=32, rep=r, which="keys", n_keep=None, group="keys-full")) for r in range(40)]
        T += [("mt", dict(sid=33, rep=r, which="keys", n_keep=1000, group="keys-n1000")) for r in range(40)]
    elif name == "nba":
        T += [("nba", dict(sid=40, rep=y, year=y, group="season")) for y in sorted(SEASONS)]
    return T


if __name__ == "__main__":
    NAME = sys.argv[1]
    ncpu = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    TWIN = len(sys.argv) > 3 and sys.argv[3] == "twin"
    KSPREAD = len(sys.argv) > 3 and sys.argv[3] == "kspread"
    EXTRA = len(sys.argv) > 3 and sys.argv[3] == "extra"
    TAG = NAME + ("_twin" if TWIN else "") + ("_kspread" if KSPREAD else "") + ("_extra" if EXTRA else "")
    if NAME == "nba":
        SEASONS = R.nba_seasons(20)
    T = tasks_for(NAME)
    t0 = time.time()
    S, P, B, Q = [], [], [], []
    with Pool(ncpu, initializer=init) as pool:
        for i, res in enumerate(pool.imap_unordered(run_task, T)):
            for mt, rows, prow, board, split in res:
                for r in rows: S.append({**mt, **r})
                for r in prow: P.append({**mt, **r})
                B.append({**mt, **board})
                for r in split: Q.append({**mt, **r})
            if i % 10 == 0:
                print(f"{NAME} {i+1}/{len(T)} {time.time()-t0:.0f}s", flush=True)
    for nm, L in (("search", S), ("pairs", P), ("boards", B), ("split", Q)):
        if (KSPREAD or EXTRA) and nm not in ("search", "boards" if EXTRA else "search"):
            continue
        pd.DataFrame(L).to_csv(f"{OUT}/raw/main_{TAG}_{nm}.csv.gz", index=False)
    print("done", NAME, time.time() - t0, flush=True)

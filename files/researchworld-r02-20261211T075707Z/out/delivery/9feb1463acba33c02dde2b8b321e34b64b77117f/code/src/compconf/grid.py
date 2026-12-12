"""Grid definitions and a dynamic work queue (directory locks) for the simulation."""
import json, os, sys, time, itertools, traceback
import numpy as np
import pandas as pd

KINDS = ("LN-hom", "LN-het", "DIR", "MIX")
B_TARGETS = (0.03, 0.1, 0.3, 0.6)
N_CALS = (100, 500, 2000)


def build_regimes(cache, K=3, d=3, kinds=KINDS + ("DM",), bs=B_TARGETS):
    """theta tuned once per (kind, target b) and cached (JSON)."""
    from .generators import tune_theta
    cache = str(cache)
    tab = json.load(open(cache)) if os.path.exists(cache) else {}
    for kind in kinds:
        for bt in bs:
            key = f"{kind}|{bt}|K{K}"
            if key not in tab:
                th, b = tune_theta(kind, bt, K=K, d=d)
                tab[key] = [th, b]
    json.dump(tab, open(cache, "w"), indent=1)
    return tab


def tasks_continuous(tab, reps, block, K=3, d=3, n_cals=N_CALS, kinds=KINDS, tag="main", bs=B_TARGETS, kw=None):
    T = []
    for ci, (kind, bt, n) in enumerate(itertools.product(kinds, bs, n_cals)):
        th, b = tab[f"{kind}|{bt}|K{K}"]
        reg = dict(kind=kind, theta=th, b=b, K=K, d=d, name=f"{kind}|b{bt}")
        for r0 in range(0, reps, block):
            T.append(dict(id=f"{tag}-{kind}-b{bt}-n{n}-r{r0:04d}", kind="cont", regime=reg, n_cal=n,
                          seeds=[hash_seed(tag, kind, bt, n, r) for r in range(r0, min(r0 + block, reps))], **({"kw": kw} if kw else {})))
    return T


def hash_seed(*parts):
    import zlib
    return zlib.crc32("|".join(map(str, parts)).encode()) & 0x7FFFFFFF


def run_task(t, outdir, **kw):
    from .sim import run_rep
    from .discrete import run_rep_discrete
    rows = []
    for sd in t["seeds"]:
        if t["kind"] == "c6":
            from .nocf import run_rep_nocf
            rr = run_rep_nocf(t["regime"], t["n_cal"], sd, **{**t.get("kw", {}), **kw})
        elif t["kind"] == "baselines":
            from .baselines_k3 import run_rep_baselines
            rr = run_rep_baselines(t["regime"], t["n_cal"], sd, **{**t.get("kw", {}), **kw})
        elif t["kind"] == "cont":
            rr = run_rep(t["regime"], t["n_cal"], sd, **{**t.get("kw", {}), **kw})
        else:
            rr = run_rep_discrete(t["regime"], t["n_cal"], sd, **{**t.get("kw", {}), **kw})
        rows += rr
    df = pd.DataFrame(rows)
    tmp = os.path.join(outdir, t["id"] + ".tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, os.path.join(outdir, t["id"] + ".parquet"))


def worker(tasks, outdir, lockdir, wid):
    import warnings
    warnings.filterwarnings("ignore")
    for t in tasks:
        if os.path.exists(os.path.join(outdir, t["id"] + ".parquet")):
            continue
        try:
            os.mkdir(os.path.join(lockdir, t["id"]))
        except FileExistsError:
            continue
        t0 = time.time()
        try:
            run_task(t, outdir)
            print(f"[w{wid}] {t['id']} done in {time.time() - t0:.0f}s", flush=True)
        except Exception:
            traceback.print_exc()
            print(f"[w{wid}] {t['id']} FAILED", flush=True)


def run_queue(tasks, outdir, nproc):
    import multiprocessing as mp
    lockdir = os.path.join(outdir, "locks")
    os.makedirs(lockdir, exist_ok=True)
    ps = [mp.Process(target=worker, args=(tasks, outdir, lockdir, i)) for i in range(nproc)]
    [p.start() for p in ps]
    [p.join() for p in ps]


def tasks_dm(tab, reps, block, d=3, n_cals=N_CALS, N=50, tag="main"):
    T = []
    for bt, n in itertools.product(B_TARGETS, n_cals):
        th, b = tab[f"DM|{bt}|K3"]
        reg = dict(kind="DM", theta=th, b=b, d=d, N=N, categorical=False, name=f"DM|b{bt}")
        for r0 in range(0, reps, block):
            T.append(dict(id=f"{tag}-DM-N{N}-b{bt}-n{n}-r{r0:04d}", kind="disc", regime=reg, n_cal=n,
                          seeds=[hash_seed(tag, "DM", N, bt, n, r) for r in range(r0, min(r0 + block, reps))]))
    return T


def tasks_ties(reps, block, d=3, Ns=(10, 50, 100), n_cals=(100, 500), tag="ties"):
    from .generators import tune_theta
    T = []
    for N in Ns:
        th, b = tune_theta("DM", 0.3, N=N)
        for n in n_cals:
            reg = dict(kind="DM", theta=th, b=b, d=d, N=N, categorical=True, name=f"DMcat|N{N}")
            for r0 in range(0, reps, block):
                T.append(dict(id=f"{tag}-N{N}-n{n}-r{r0:04d}", kind="disc", regime=reg, n_cal=n,
                              seeds=[hash_seed(tag, N, n, r) for r in range(r0, min(r0 + block, reps))],
                              kw={"n_cx": 600}))
    return T

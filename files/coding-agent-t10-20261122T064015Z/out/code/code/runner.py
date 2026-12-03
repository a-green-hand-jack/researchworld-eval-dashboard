"""Monte-Carlo runner. Each task = (cell, rep range); every replicate has its own seed derived from
(BASE_SEED, crc32(cell name), rep), so results are independent of chunking / worker count and all methods see
exactly the same data within a replicate (common random numbers).  Output: results/raw/<exp>/<cell>__<chunk>.npz
"""
import os, sys, zlib, time, argparse, json
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(__file__))
import ppilib as P
import sources as S

BASE_SEED = 20261122
CHUNK = 50
_cache = {}

def get_source(name):
    if name not in _cache:
        _cache[name] = S.make_source(name)
    return _cache[name]

def cell_name(src, n, N):
    return f"{src}|n={n}|N={N}"

def rep_rng(cell, rep):
    return np.random.default_rng(np.random.SeedSequence([BASE_SEED, zlib.crc32(cell.encode()), rep]))

def run_task(args):
    exp, src, n, N, r0, r1, outdir = args
    cell = cell_name(src, n, N)
    fn = f"{outdir}/{cell.replace('|', '_').replace('=', '')}__{r0:05d}.npz"
    if os.path.exists(fn):
        return fn, 0.0
    t0 = time.time()
    s = get_source(src)
    rows = {}
    for rep in range(r0, r1):
        rng = rep_rng(cell, rep)
        Y, fL, fU = s.sample(rng, n, N)
        out = P.run_all(Y, fL, fU, rng, m_oracle=s.m_oracle)
        for m, (e, se, lam) in out.items():
            rows.setdefault(m, []).append((e, se, lam))
    arr = {f"{m}": np.array(v) for m, v in rows.items()}   # (reps, 3): est, se, lam
    np.savez(fn + ".tmp.npz", theta=s.theta, rep0=r0, **arr)
    os.replace(fn + ".tmp.npz", fn)
    return fn, time.time() - t0

def make_tasks(exp, cells, reps, outdir):
    os.makedirs(outdir, exist_ok=True)
    tasks = []
    for (src, n, N) in cells:
        for r0 in range(0, reps, CHUNK):
            tasks.append((exp, src, n, N, r0, min(r0 + CHUNK, reps), outdir))
    # longest first: cost ~ grows with n and N
    tasks.sort(key=lambda t: -(t[2] * 20 + t[3]))
    return tasks

def run_pool(tasks, workers):
    t0 = time.time(); done = 0; tot = 0.0
    with Pool(workers) as pool:
        for fn, dt in pool.imap_unordered(run_task, tasks):
            done += 1; tot += dt
            if done % 50 == 0 or done == len(tasks):
                print(f"[{time.time()-t0:7.1f}s] {done}/{len(tasks)} tasks, cpu-time {tot:.0f}s", flush=True)

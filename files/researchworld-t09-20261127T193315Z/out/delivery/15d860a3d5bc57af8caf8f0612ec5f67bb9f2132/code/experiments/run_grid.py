"""Run a grid: python experiments/run_grid.py E1 --out /hutian/results [--part i/N] [--workers 2]

Writes <out>/<grid>[.part].parquet (one row per assignment replicate).  Re-running skips finished tasks
(task results are cached as one parquet per (cell, graph) under <out>/<grid>.cache)."""
import argparse
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
from experiments.grids import GRIDS  # noqa: E402
from netsim.bench import run_task  # noqa: E402


def key(spec, g):
    return hashlib.sha256((json.dumps(spec, sort_keys=True) + f"|{g}").encode()).hexdigest()[:16]


def work(a):
    spec, g, path = a
    if os.path.exists(path):
        return path
    rows = run_task((spec, g))
    pd.DataFrame(rows).to_parquet(path + ".tmp")
    os.replace(path + ".tmp", path)
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("grid")
    ap.add_argument("--out", default="/hutian/results")
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    i, N = map(int, a.part.split("/"))
    cells = GRIDS[a.grid]()
    cache = os.path.join(a.out, a.grid + ".cache")
    os.makedirs(cache, exist_ok=True)
    tasks = [(s, g, os.path.join(cache, key(s, g) + ".parquet")) for s in cells for g in range(s["G"])]
    tasks = tasks[i::N]
    if a.limit:
        tasks = tasks[: a.limit]
    t0 = time.time()
    done = 0
    with Pool(a.workers) as pool:
        for _ in pool.imap_unordered(work, tasks):
            done += 1
            if done % 20 == 0 or done == len(tasks):
                print(f"[{a.grid} {a.part}] {done}/{len(tasks)} tasks, {time.time()-t0:.0f}s", flush=True)
    paths = [t[2] for t in tasks]
    df = pd.concat([pd.read_parquet(p) for p in paths], ignore_index=True)
    df.to_parquet(os.path.join(a.out, f"{a.grid}.part{i}of{N}.parquet"))
    print("done", len(df), "rows", flush=True)

"""Run a named suite of cells (suites.py) in parallel with resume: each cell writes results/<suite>/<cell>.{reps,graph,theory}.parquet.
Usage: python -m netgate.sweep SUITE [--workers 2] [--shard i/m] [--limit k] [--reverse]"""
from __future__ import annotations
import argparse, os, sys, time, traceback
from multiprocessing import Pool
import pandas as pd
from . import suites, run

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "results")


def _do(args):
    suite, spec = args
    d = os.path.join(ROOT, suite)
    os.makedirs(d, exist_ok=True)
    f = os.path.join(d, spec["cell"] + ".reps.parquet")
    if os.path.exists(f):
        return spec["cell"], 0.0, "skip"
    t = time.time()
    try:
        a, b, c = run.run_cell(spec)
    except Exception:
        return spec["cell"], time.time() - t, "ERROR " + traceback.format_exc()[-400:]
    for df, nm in ((b, "graph"), (c, "theory")):
        df.to_parquet(os.path.join(d, spec["cell"] + f".{nm}.parquet"))
    cfg = pd.DataFrame([{k: str(v) for k, v in spec.items() if k != "est"} | {"est": ",".join(spec["est"])}])
    cfg.to_parquet(os.path.join(d, spec["cell"] + ".cfg.parquet"))
    a.to_parquet(f)           # written last: marks the cell done
    return spec["cell"], time.time() - t, "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("suite"); ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--shard", default="0/1"); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--reverse", action="store_true", help="walk the cells from the end (a second job on a suite that is already running)")
    a = ap.parse_args()
    cells = suites.SUITES[a.suite]()
    i, m = map(int, a.shard.split("/"))
    cells = [c for k, c in enumerate(cells) if k % m == i]
    if a.reverse:
        cells = cells[::-1]
    if a.limit:
        cells = cells[: a.limit]
    print(f"suite {a.suite}: {len(cells)} cells", flush=True)
    t0 = time.time()
    with Pool(a.workers) as p:
        for k, (cell, sec, st) in enumerate(p.imap_unordered(_do, [(a.suite, c) for c in cells])):
            print(f"[{k+1}/{len(cells)}] {cell} {sec:.0f}s {st} (elapsed {time.time()-t0:.0f}s)", flush=True)
    print("HUTIAN_WAKE: suite %s finished" % a.suite, flush=True)


if __name__ == "__main__":
    main()

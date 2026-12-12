#!/usr/bin/env python3
"""Run (benchmark, split, S, partition) cells; resumable (skips existing result files).
usage: run_grid.py --bench bbh --cells interp:all:0-19 extrap:all:0-19 interp:30:0-9 ...
"""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bpred import runner

ap = argparse.ArgumentParser()
ap.add_argument("--bench", required=True)
ap.add_argument("--cells", nargs="+", required=True, help="split:S:lo-hi   (S='all' or int)")
ap.add_argument("--out", default="/hutian/results_raw")
ap.add_argument("--R_final", type=int, default=50)
ap.add_argument("--R_tune", type=int, default=4)
ap.add_argument("--methods", nargs="*", default=None, help="subset of runner.METHODS (default: all)")
ap.add_argument("--ks", type=int, nargs="+", default=list(runner.KS))
a = ap.parse_args()
t0 = time.time()
for spec in a.cells:
    split, S, rng_ = spec.split(":")
    lo, hi = map(int, rng_.split("-"))
    Sv = None if S == "all" else int(S)
    for part in range(lo, hi + 1):
        path = os.path.join(a.out, a.bench, f"{split}_S{S}_p{part}.npz")
        if os.path.exists(path):
            continue
        runner.run_cell(a.bench, split, Sv, part, path + ".tmp.npz", ks=tuple(a.ks), R_final=a.R_final, R_tune=a.R_tune, methods=a.methods)
        os.replace(path + ".tmp.npz", path)
        print(f"HUTIAN_PROGRESS {a.bench} {spec} p={part} elapsed {time.time()-t0:.0f}s", flush=True)

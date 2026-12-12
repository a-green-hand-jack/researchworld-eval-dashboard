"""usage: run_cell.py <source> <n> <N> <reps> [mean|quant|both] [seed] [rep0]  -> results/cells/<source>_n<n>_N<N>[_r<rep0>].npz"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calppi.paths import RESULTS
from calppi.pools import get_source
from calppi.sim import run_cell, save_cell

name, n, N, reps = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
what = sys.argv[5] if len(sys.argv) > 5 else "both"
seed = int(sys.argv[6]) if len(sys.argv) > 6 else 0
rep0 = int(sys.argv[7]) if len(sys.argv) > 7 else 0
outdir = os.environ.get("CELLS", os.path.join(RESULTS, "cells"))
os.makedirs(outdir, exist_ok=True)
src = get_source(name)
out, meta = run_cell(src, n, N, reps, seed=seed, mean=what in ("mean", "both"), quant=what in ("quant", "both"), rep0=rep0, log=sys.stderr)
meta["what"] = what
save_cell(f"{outdir}/{name}_n{n}_N{N}_{what}_s{seed}_r{rep0}.npz", out, meta)
print("done", name, n, N, meta["seconds"])

"""Ablation of the number of folds K and bins B (n,N fixed): usage ablate_KB.py <source> <n> <N> <reps> <K> <B> -> results/ablKB/..."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calppi.paths import RESULTS
from calppi.pools import get_source
from calppi.sim import run_cell, save_cell
name, n, N, reps, K, B = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
os.makedirs(os.path.join(RESULTS, "ablKB"), exist_ok=True)
out, meta = run_cell(get_source(name), n, N, reps, seed=3, K=K, B=B, mean=True, quant=True)
meta.update(what="both")
save_cell(os.path.join(RESULTS, "ablKB", f"{name}_n{n}_N{N}_K{K}_B{B}.npz"), out, meta)

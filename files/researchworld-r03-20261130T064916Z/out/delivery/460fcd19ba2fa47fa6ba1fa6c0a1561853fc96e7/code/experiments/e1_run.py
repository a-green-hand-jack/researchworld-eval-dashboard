"""E1: error(k) for selector x inference on a dense block, many random model splits.
usage: python3 experiments/e1_run.py <block A|E> <first_split> <last_split> <out.parquet> [kind]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from blocks import get_block
from protocol import run_split

blk, s0, s1, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
kind = sys.argv[5] if len(sys.argv) > 5 else "none"
B = get_block(blk)
Braw, models, tasks, cost, cover = B["X"], B["models"], B["tasks"], B["cost"], B["cover"]
M, N = Braw.shape
kgrid = [k for k in [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 30, 40, 60, 80] if k <= N // 2]
selectors = ["random", "variance", "centrality", "kmedoids", "pivqr", "leverage", "greedy_ridge", "aopt", "aopt_comp", "dopt", "oracle"]
methods = ["mean", "onefactor", "ridge", "knn", "fa", "ppca", "trees", "softimpute"]
scope = {"trees": dict(selectors=["random", "aopt", "aopt_comp", "greedy_ridge", "kmedoids", "pivqr"]),
         "softimpute": dict(selectors=["random", "aopt", "greedy_ridge"], ks=[1, 3, 5, 10, 20, 40]),
         "ppca": dict(selectors=["random", "aopt", "greedy_ridge"])}
D, C, I = [], [], []
for sid in range(s0, s1):
    rng = np.random.default_rng(1000 + sid)
    p = rng.permutation(M); nt = int(round(0.2 * M))
    te, hi = p[:nt], p[nt:]
    df, cal, info = run_split(Braw, hi, te, selectors, methods, kgrid, kind=kind, seed=1000 + sid, cost=cost, cover=cover, scope=scope,
                              split_id=sid, block=blk)
    D.append(df); C.append(cal); I.append(info)
    print("split", sid, info, flush=True)
    pd.concat(D).to_parquet(out)
    pd.concat(C).to_parquet(out.replace(".parquet", "_calib.parquet"))
    pd.DataFrame(I).to_csv(out.replace(".parquet", "_info.csv"), index=False)
print("done", flush=True)

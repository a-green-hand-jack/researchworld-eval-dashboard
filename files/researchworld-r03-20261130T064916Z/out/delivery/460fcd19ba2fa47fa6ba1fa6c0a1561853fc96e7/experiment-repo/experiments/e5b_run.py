"""E5b: ablations on block A (same split ids / seeds / test sets as E1): history size M_h (random subsample of the E1 history), FA rank (fixed r and task-CV rank).
usage: python3 experiments/e5b_run.py <hist|rank> <first_split> <last_split> <out.parquet>"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from blocks import get_block
from protocol import run_split

mode, s0, s1, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
B = get_block("A"); Braw = B["X"]; M, N = Braw.shape
kgrid = [1, 2, 3, 5, 8, 12, 20, 40]
D, C = [], []
for sid in range(s0, s1):
    rng = np.random.default_rng(1000 + sid)
    p = rng.permutation(M); nt = int(round(0.2 * M)); te, hi = p[:nt], p[nt:]
    if mode == "hist":
        for mh in [30, 45, 60]:
            h = np.random.default_rng(5000 + sid).permutation(hi)[:mh]
            df, cal, info = run_split(Braw, h, te, ["random", "kmedoids", "greedy_ridge", "aopt_comp"], ["fa", "ridge", "mean"], kgrid, n_draw=(20, 2), seed=1000 + sid,
                                      cost=B["cost"], cover=B["cover"], split_id=sid, block="A")
            df["hist"] = mh; D.append(df)
    else:
        ms = ["fa", "ridge", "fa_tcv"] + [f"fa_r{r}" for r in (1, 2, 3, 5, 8, 12, 16, 24)]
        df, cal, info = run_split(Braw, hi, te, ["random", "aopt_comp", "greedy_ridge"], ms, kgrid, n_draw=(20, 2), seed=1000 + sid,
                                  cost=B["cost"], cover=B["cover"], split_id=sid, block="A")
        df["hist"] = len(hi); D.append(df)
    print("split", sid, info, flush=True)
    pd.concat(D).to_parquet(out)
print("done", flush=True)

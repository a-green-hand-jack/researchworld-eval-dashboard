"""E5: ablations on block A (same split ids/seeds as E1): transform (rank-normal, logit), mixture (mfa).
usage: python3 experiments/e5_run.py <kind none|rank|logit> <methods comma> <first_split> <last_split> <out.parquet>"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from blocks import get_block
from protocol import run_split

kind, methods, s0, s1, out = sys.argv[1], sys.argv[2].split(","), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
B = get_block("A"); Braw = B["X"]; M, N = Braw.shape
kgrid = [1, 2, 3, 5, 8, 12, 20, 40]
selectors = ["random", "kmedoids", "greedy_ridge", "aopt", "aopt_comp"]
D, C = [], []
for sid in range(s0, s1):
    rng = np.random.default_rng(1000 + sid)
    p = rng.permutation(M); nt = int(round(0.2 * M))
    df, cal, info = run_split(Braw, p[nt:], p[:nt], selectors, methods, kgrid, n_draw=(20, 2), kind=kind, seed=1000 + sid, cost=B["cost"],
                              cover=B["cover"], split_id=sid, block="A")
    df["kind"] = kind; D.append(df)
    print("split", sid, info, flush=True)
    pd.concat(D).to_parquet(out)
print("done", flush=True)

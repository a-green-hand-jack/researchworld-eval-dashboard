"""E3: where does choosing matter?  (i) group-transfer: targets = one task-type group, candidates = tasks outside the group;
(ii) cost-aware vs cost-ignorant: error vs total evaluation cost of the chosen set (prefix of one greedy order).
usage: python3 experiments/e3_run.py <group|cost|costx> <block> <first_split> <last_split> <out.parquet>"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from blocks import get_block
from protocol import run_split

mode, blk, s0, s1, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
B = get_block(blk); Braw, cost, cover = B["X"], B["cost"], B["cover"]
M, N = Braw.shape
ty = pd.read_csv("/hutian/data/derived/task_types.csv").drop_duplicates("task").set_index("task").type.reindex(B["tasks"]).values
D, C = [], []
for sid in range(s0, s1):
    rng = np.random.default_rng(1000 + sid)                    # same split ids/seeds as E1
    p = rng.permutation(M); nt = int(round(0.2 * M)); te, hi = p[:nt], p[nt:]
    if mode == "group":
        kgrid = [1, 2, 3, 5, 8, 12, 20]
        for g in [t for t in pd.Series(ty).value_counts().index if (ty == t).sum() >= 9]:
            tg = np.where(ty == g)[0]; cd = np.where(ty != g)[0]
            sel = ["random", "covered", "centrality", "kmedoids", "pivqr", "greedy_ridge", "aopt", "aopt_comp", "aopt_group", "oracle"]
            df, cal, info = run_split(Braw, hi, te, sel, ["fa", "ridge", "mean"], kgrid, seed=1000 + sid, cost=cost, cover=cover, cand=cd, targets=tg,
                                      split_id=sid, block=f"{blk}:{g}")
            df["group"] = g; D.append(df); C.append(cal.assign(group=g))
    else:
        kgrid = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 30]
        sel = ["random", "cheapest", "covered", "aopt", "aopt_cost", "aopt_comp", "aopt_comp_cost"]
        if mode == "costx":   # exploratory extension: larger k so that large budgets can be spent by the cost-aware order (exploratory, amendment 2)
            kgrid = [k for k in [1, 2, 3, 5, 8, 12, 20, 30, 40, 60, 80, 100, 120] if k <= N]
            sel = ["random", "cheapest", "aopt_comp", "aopt_comp_cost"]
        df, cal, info = run_split(Braw, hi, te, sel, ["fa", "ridge", "mean"], kgrid, seed=1000 + sid, cost=cost, cover=cover, split_id=sid, block=blk)
        df["group"] = "all"; D.append(df); C.append(cal.assign(group="all"))
    print("split", sid, flush=True)
    pd.concat(D).to_parquet(out); pd.concat(C).to_parquet(out.replace(".parquet", "_calib.parquet"))
print("done", flush=True)

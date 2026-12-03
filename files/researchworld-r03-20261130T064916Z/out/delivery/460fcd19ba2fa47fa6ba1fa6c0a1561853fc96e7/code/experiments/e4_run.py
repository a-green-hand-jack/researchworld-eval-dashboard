"""E4: distribution shift.  temporal: history = models whose first results commit is before a cutoff, test = the next 20% of models by that date
(three cutoffs); family: leave-one-organisation-out (organisation = model_dir prefix before '__'), organisations with >= 3 models in the block.
usage: python3 experiments/e4_run.py <temporal|family> <block> <out.parquet>"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from blocks import get_block
from protocol import run_split

mode, blk, out = sys.argv[1], sys.argv[2], sys.argv[3]
B = get_block(blk); Braw, cost, cover, models = B["X"], B["cost"], B["cover"], B["models"]
M, N = Braw.shape
fc = json.load(open("/hutian/data/derived/mteb_first_commit.json"))
date = pd.to_datetime(pd.Series([fc.get(m) for m in models]), utc=True)
kgrid = [1, 2, 3, 5, 8, 12, 20, 30]
selectors = ["random", "covered", "kmedoids", "pivqr", "greedy_ridge", "aopt", "aopt_comp"]
methods = ["mean", "ridge", "knn", "fa", "trees"]
scope = {"trees": dict(selectors=["random", "aopt_comp", "greedy_ridge"])}
splits = []
if mode == "temporal":
    order = np.argsort(date.values, kind="stable"); nt = int(round(0.2 * M))
    for j, hf in enumerate([0.5, 0.65, 0.8]):
        nh = int(round(hf * M)); hi = order[:nh]; te = order[nh:nh + nt]
        splits.append((f"T{j}", hi, te))
else:
    org = pd.Series([m.split("__")[0] for m in models])
    for o in org.value_counts()[lambda s: s >= 3].index:
        te = np.where(org == o)[0]; hi = np.where(org != o)[0]
        splits.append((f"F:{o}", hi, te))
D, C = [], []
for i, (name, hi, te) in enumerate(splits):
    df, cal, info = run_split(Braw, hi, te, selectors, methods, kgrid, n_draw=(30, 5), seed=2000 + i, cost=cost, cover=cover, scope=scope,
                              split_id=i, block=blk)
    df["shift"] = name; df["n_hist"] = len(hi); D.append(df); C.append(cal.assign(shift=name))
    print(name, len(hi), len(te), info, flush=True)
    pd.concat(D).to_parquet(out); pd.concat(C).to_parquet(out.replace(".parquet", "_calib.parquet"))
print("done")

"""R9 (post hoc), same-rule version: on the OLLB sub-task board (m=39) the price of a free plan (any delta_j, cost sum_b mean_{j in b} delta_j in benchmark-mean points)
against the price of a bundle-constrained plan (every sub-task of a benchmark lifted by the same x_b; cost sum_b x_b, and the realised cost of that plan in the free unit).
The same 30 targets, rivals (all other models), rule on all 39 tasks, budgets (per-task caps in points). The free rows are read from results/r9_ollb.csv (granularity == free).
usage: run_r9b.py OUT.csv [shard n_shards]"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from lbprice import rules as R
from lbprice.bundled import price_bundled
from lbprice.boards import load_ollb
out = sys.argv[1]; shard, ns = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, 1)
BUDGETS = (5.0, 10.0, 20.0, 100.0)
RULES = ["mean", "meanh", "zmean", "median", "min", "plurality", "copeland", "borda"]
b39 = load_ollb("m39"); S = b39["S"]; g = b39["groups"]; sig = S.std(axis=0)
top = list(np.argsort(-b39["official"], kind="stable")[:30])
rows = []; t0 = time.time()
for i, t in enumerate(top):
    if i % ns != shard: continue
    for rule in RULES:
        rr, w = ("mean", b39["w_h"]) if rule == "meanh" else (rule, None)
        for B in BUDGETS:
            p = price_bundled(rr, S, t, B, g, w=w, sigma=sig, time_limit=30.0)
            rows.append(dict(target=int(t), model=b39["names"][t], rank_official=i + 1, rule=rule, B=B, feasible=p["feasible"],
                             cost_bundle_nominal=p["cost_bundle"] if p["feasible"] else np.nan, cost_bundle_realised=p["cost_real"] if p["feasible"] else np.nan,
                             depth_pts=p["depth"] if p["feasible"] else np.nan, k=p["breadth"] if p["feasible"] else np.nan, status=p["status"], mip_gap=p["mip_gap"], verified=p["verified"]))
    print(t, len(rows), round(time.time() - t0), flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
print("done", len(rows))

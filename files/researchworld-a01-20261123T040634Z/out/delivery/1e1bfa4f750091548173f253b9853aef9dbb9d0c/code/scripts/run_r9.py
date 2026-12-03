"""R9 (post hoc): the value of granularity on OLLB. The same 30 targets and rivals, price under each rule on the sub-task board (m=39, 'free') and on the benchmark board (m=6 raw means, 'bundled').
Cost unit: benchmark-mean points. On m6raw a boost of x points to a benchmark costs x; on m39 the cost is sum_b mean_{j in b} delta_j, so that a bundled plan (all sub-tasks of b lifted by x) costs the same on both boards.
For rules that are functions of the benchmark means (mean = meanh) free <= bundled holds exactly; for the other rules the two boards apply the rule to different task sets, so the comparison is between board designs.
usage: run_r9.py OUT.csv [shard n_shards]"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from lbprice import solvers as SV, rules as R
from lbprice.curves import RULES_C
from lbprice.boards import load_ollb
out = sys.argv[1]; shard, ns = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, 1)
BUDGETS = (5.0, 10.0, 20.0, 100.0)
b39, b6 = load_ollb("m39"), load_ollb("m6raw"); assert b39["names"] == b6["names"]
top = list(np.argsort(-b39["official"], kind="stable")[:30]); nb = np.bincount(b39["groups"], minlength=6)
rows = []; t0 = time.time()
for i, t in enumerate(top):
    if i % ns != shard: continue
    for gran, b in (("free", b39), ("bundled", b6)):
        S = b["S"]; sig = S.std(axis=0)
        kappa = 1.0 / nb[b39["groups"]] if gran == "free" else np.ones(S.shape[1])
        for rule in RULES_C + (["meanh"] if gran == "free" else []):
            rr, w = ("mean", b39["w_h"]) if rule == "meanh" else (rule, None)
            A = R.scores(S, rr, kw_cache=False, **({"sigma": sig} if rr == "zmean" else ({"w": w} if w is not None else {})))
            gap0 = float(np.delete(A, t).max() - A[t])
            for B in BUDGETS:
                p = SV.price(rr, S, t, B, ceil=100.0, kappa=kappa, gamma=1, objective="depth", time_limit=30.0, sigma=sig, w=w)
                rows.append(dict(target=int(t), model=b["names"][t], rank_official=i + 1, granularity=gran, rule=rule, B=B, gap0=gap0, feasible=p["feasible"],
                                 cost_bm_points=p["cost"] if p["feasible"] else np.nan, depth_pts=p["depth"] if p["feasible"] else np.nan, k=p["breadth"] if p["feasible"] else np.nan,
                                 m=S.shape[1], mip_gap=p["mip_gap"], verified=p["verified"]))
    print(t, len(rows), round(time.time() - t0), flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
print("done", len(rows))

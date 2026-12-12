"""E10/E11/E12: geometry x scale factorial on one generator, K in {3,10}, TV in {.05,.10,.20}, fitted and oracle predictor.
Usage: e10_factorial.py FAMILY OUT.csv.gz [R] [ndiag] [K ...]   (ndiag != 2000 runs the n_diag sensitivity subset of scales)
Seeds: E10_SEED0 (env, default 50_000_000) + 100_000*K + 1000*round(100*TV) + rep (a block not used by E1-E9); identical across generators."""
import sys, time, itertools, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import factorial

fam, out = sys.argv[1], sys.argv[2]
R = int(sys.argv[3]) if len(sys.argv) > 3 else 100
ndiag = int(sys.argv[4]) if len(sys.argv) > 4 else 2000
Ks = [int(k) for k in sys.argv[5:]] or [3, 10]
rows, t0 = [], time.time()
scales = factorial.SCALES if ndiag == 2000 else ("none", "xa2", "xa3", "orc")
for K, tv in itertools.product(Ks, (0.05, 0.10, 0.20)):
    for r in range(R):
        seed = int(os.environ.get("E10_SEED0", 50_000_000)) + 100_000 * K + 1000 * int(round(tv * 100)) + r
        res = factorial.run_rep_fact(fam, K, tv, seed, sizes=dict(ndiag=ndiag), scales=scales, mcls=(ndiag == 2000),
                                     nvol=12 if ndiag == 2000 else 0)
        for d in res:
            d["rep"] = r
        rows += res
    print(f"{fam} K={K} tv={tv} ndiag={ndiag} done {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
print(f"HUTIAN_WAKE: {fam} ndiag={ndiag} K={Ks} done {time.time()-t0:.0f}s", flush=True)

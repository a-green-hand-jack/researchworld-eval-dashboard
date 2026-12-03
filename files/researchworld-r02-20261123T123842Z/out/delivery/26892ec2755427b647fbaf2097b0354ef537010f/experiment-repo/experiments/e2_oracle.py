"""E2 variant with the oracle predictor (true centre p(x)) to isolate the noise mechanism from predictor error.
Usage: e2_oracle.py FAMILY OUT.csv.gz [R]"""
import sys, time, itertools, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import runner
fam, out = sys.argv[1], sys.argv[2]
R = int(sys.argv[3]) if len(sys.argv) > 3 else 100
rows, t0 = [], time.time()
for K in (3, 10):
    tv = 0.10
    for r in range(R):
        seed = 20_000_000 + 100_000 * K + r
        res = runner.run_rep(fam, K, tv, seed, grid=True, mondrian=False, oracle=True)
        for d in res: d["rep"] = r
        rows += res
    print(f"{fam} K={K} done {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)

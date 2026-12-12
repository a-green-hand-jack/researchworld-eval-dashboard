"""E2/E4: the 42-cell grid (generator x K x TV). Usage: e2_grid.py FAMILY OUT.csv.gz [R] [first_rep]"""
import sys, time, itertools, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import runner

fam, out = sys.argv[1], sys.argv[2]
R = int(sys.argv[3]) if len(sys.argv) > 3 else 100
first = int(sys.argv[4]) if len(sys.argv) > 4 else 0
DEV = {("ln", 3, 0.10), ("dir", 3, 0.10)}
rows = []
t0 = time.time()
for K, tv in itertools.product((3, 10), (0.05, 0.10, 0.20)):
    for r in range(first, first + R):
        seed = 10_000_000 + 100_000 * K + 1000 * int(tv * 100) + r  # same seeds across families
        res = runner.run_rep(fam, K, tv, seed, grid=True, mondrian=True)
        for d in res:
            d["rep"] = r
            d["dev"] = (fam, K, tv) in DEV
        rows += res
    print(f"HUTIAN_WAKE: {fam} K={K} tv={tv} done {time.time()-t0:.0f}s" if (K, tv) == (10, 0.20) else f"{fam} K={K} tv={tv} done {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)

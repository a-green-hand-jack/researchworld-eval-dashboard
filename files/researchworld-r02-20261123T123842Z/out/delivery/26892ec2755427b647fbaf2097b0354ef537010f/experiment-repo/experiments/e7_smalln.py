"""E7 (H4): calibration size n in {50,100,500,2000}; plain vs Mondrian (bins of ||p-hat||_2 terciles) for euc and pw; K=10, TV=.10.
Usage: e7_smalln.py FAMILY OUT.csv.gz [R]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import runner
fam, out = sys.argv[1], sys.argv[2]; R = int(sys.argv[3]) if len(sys.argv) > 3 else 200
rows, t0 = [], time.time()
for n in (50, 100, 500, 2000):
    for r in range(R):
        res = runner.run_rep(fam, 10, 0.10, 40_000_000 + 100_000 * n + r, n_cal=n, mondrian=True, volume=False, foils=False,
                             sizes=dict(m=4000))
        for d in res: d["rep"] = r
        rows += res
    print(f"{fam} n={n} done {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)

"""E8: robustness of the conclusions to design choices: alpha, predictor training size, diagnostic size, calibration size, K.
Usage: e8_sensitivity.py FAMILY OUT.csv.gz [R]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import runner
fam, out = sys.argv[1], sys.argv[2]; R = int(sys.argv[3]) if len(sys.argv) > 3 else 60
V = {"base": dict(), "alpha0.05": dict(alpha=0.05), "alpha0.2": dict(alpha=0.2), "ntrain500": dict(sizes=dict(ntrain=500)),
     "ntrain8000": dict(sizes=dict(ntrain=8000)), "ndiag500": dict(sizes=dict(ndiag=500)), "ndiag8000": dict(sizes=dict(ndiag=8000)),
     "ncal200": dict(n_cal=200), "K5": dict(K=5)}
rows, t0 = [], time.time()
for name, kw in V.items():
    kw = dict(kw); K = kw.pop("K", 10)
    for r in range(R):
        res = runner.run_rep(fam, K, 0.10, 60_000_000 + r, grid=True, volume=False, foils=False, **kw)
        for d in res: d.update(rep=r, variant=name)
        rows += res
    print(f"{fam} {name} done {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)

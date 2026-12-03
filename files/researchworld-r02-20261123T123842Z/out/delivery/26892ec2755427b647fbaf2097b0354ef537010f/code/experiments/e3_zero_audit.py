"""E3 (H3, audit (c)): zero-inflated Dirichlet, zero-threshold tau sweeps the boundary mass; zero-replacement delta in {1e-6,1e-4,1e-2}
for the delta-dependent scores (Aitchison clr, ilr-Mahalanobis, Dirichlet density, HPD, ilr-Gaussian); delta-free scores (euc, hel, pw) repeat.
Usage: e3_zero_audit.py OUT.csv.gz [R]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import runner
out = sys.argv[1]; R = int(sys.argv[2]) if len(sys.argv) > 2 else 100
rows, t0 = [], time.time()
for tau in (0.0, 0.03, 0.1, 0.3, 1.0):
    for delta in (1e-6, 1e-4, 1e-2):
        for K in (10,):
            for r in range(R):
                seed = 30_000_000 + 1000 * int(tau * 100) + r      # same data across delta
                res = runner.run_rep("zidir", K, 0.10, seed, volume=(r < 30), delta=delta, zi_tau=tau, nvol=20)
                for d in res: d.update(rep=r, tau=tau, delta=delta)
                rows += res
        print(f"tau {tau} done {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
print("HUTIAN_WAKE: e3 done", flush=True)

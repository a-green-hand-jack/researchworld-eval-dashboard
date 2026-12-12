"""E18c (Brief rev. 6, item 5): rho-hat on the E15/E16 cells (post hoc: regenerated from the E15 seeds, same data). Usage: e18c_rho_e16.py FAMILY OUT.csv SEED0 [R]
Group B (hln2, hdir2, cdir2, pe2, hmix2) SEED0 = 70_000_000; group A (hln, hdir, cdir, pe, hmis) 80_000_000, seeds as e15_h16.py."""
import sys, os, itertools, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pandas as pd
from compconf import h16

fam, out, seed0 = sys.argv[1], sys.argv[2], int(sys.argv[3])
R = int(sys.argv[4]) if len(sys.argv) > 4 else 100
rows, t0 = [], time.time()
for K, tv in itertools.product((3, 10), (0.05, 0.10, 0.20)):
    for r in range(R):
        seed = seed0 + 100_000 * K + 1000 * int(round(tv * 100)) + r
        rows.append(dict(family=fam, K=K, tv=tv, rep=r, seed=seed, **h16.rho_hat_only(fam, K, tv, seed)))
    print(f"{fam} K={K} tv={tv} done {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
print("HUTIAN_WAKE: e18c", fam, "done", flush=True)

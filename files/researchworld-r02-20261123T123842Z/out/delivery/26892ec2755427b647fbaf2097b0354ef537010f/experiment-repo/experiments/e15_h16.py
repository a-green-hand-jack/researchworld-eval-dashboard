"""E15 (Brief rev. 5, H16): grouping vs rescaling on the same sigma-hat. Usage: e15_h16.py FAMILY OUT.csv.gz SEED0 [R] [K ...]
Seeds: SEED0 + 100_000*K + 1000*round(100*TV) + rep. Group B (hln2, hdir2, cdir2, pe2, hmix2): SEED0 = 70_000_000; group A (hln, hdir, cdir, pe, hmis): 80_000_000.
Blocks used before: E1-E9 (<= 10M), E10 50M, E12 60M, E13 888000+."""
import sys, time, itertools, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import h16

fam, out, seed0 = sys.argv[1], sys.argv[2], int(sys.argv[3])
R = int(sys.argv[4]) if len(sys.argv) > 4 else 100
Ks = [int(k) for k in sys.argv[5:]] or [3, 10]
rows, t0 = [], time.time()
for K, tv in itertools.product(Ks, (0.05, 0.10, 0.20)):
    for r in range(R):
        seed = seed0 + 100_000 * K + 1000 * int(round(tv * 100)) + r
        res = h16.run_rep_h16(fam, K, tv, seed)
        for d in res:
            d["rep"] = r
        rows += res
    print(f"{fam} K={K} tv={tv} done {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
print(f"HUTIAN_WAKE: e15 {fam} K={Ks} done {time.time()-t0:.0f}s", flush=True)

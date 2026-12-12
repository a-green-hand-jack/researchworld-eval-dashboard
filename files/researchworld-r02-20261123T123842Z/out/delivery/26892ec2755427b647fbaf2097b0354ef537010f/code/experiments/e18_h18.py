"""E18 (Brief rev. 6, H18): closure of the S-gap by scale-based repair on fresh generators (hln3, hdir3, cdir3, pe3, hmix3) and controls.
Usage: e18_h18.py FAMILY OUT.csv.gz SEED0 [R] [NCAL] [K ...]
Seeds: SEED0 + 100_000*K + 1000*round(100*TV) + rep. Main 30 cells: SEED0 = 90_000_000 (n_cal 1000); n_cal controls on hln3: 91_000_000 (n_cal 200), 92_000_000 (n_cal 500).
Blocks used before: E1-E9 (<= 10M), E10 50M, E12 60M, E15/E16 70M/80M (+ hadd), E13 888000+."""
import sys, time, itertools, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pandas as pd
from compconf import h16

fam, out, seed0 = sys.argv[1], sys.argv[2], int(sys.argv[3])
R = int(sys.argv[4]) if len(sys.argv) > 4 else 100
ncal = int(sys.argv[5]) if len(sys.argv) > 5 else 1000
Ks = [int(k) for k in sys.argv[6:]] or [3, 10]
rows, t0 = [], time.time()
for K, tv in itertools.product(Ks, (0.05, 0.10, 0.20)):
    for r in range(R):
        seed = seed0 + 100_000 * K + 1000 * int(round(tv * 100)) + r
        res = h16.run_rep_h16(fam, K, tv, seed, sizes={"ncal": ncal}, h18=True)
        for d in res:
            d["rep"] = r
        rows += res
    print(f"{fam} K={K} tv={tv} ncal={ncal} done {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
print(f"HUTIAN_WAKE: e18 {fam} ncal={ncal} K={Ks} done {time.time()-t0:.0f}s", flush=True)

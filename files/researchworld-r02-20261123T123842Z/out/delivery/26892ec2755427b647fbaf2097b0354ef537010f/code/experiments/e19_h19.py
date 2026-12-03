"""E19 (Brief rev. 8, H19): audit-and-select on one synthetic cell. Protocol: results/h19_protocol.md.
Usage: e19_h19.py FAMILY K TV OUT.csv.gz [R=100] [SEED0=190000000] [GCC_REPS=1] [R0=0]
Seed of replicate rep: SEED0 + 100_000 K + 1000 round(100 TV) + rep (main block 190_000_000; the data stream uses default_rng(seed), the null/volume stream seed+1, the validation bootstrap seed+19)."""
import sys, time, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pandas as pd
from compconf import h19

fam, K, tv, out = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
R = int(sys.argv[5]) if len(sys.argv) > 5 else 100
seed0 = int(sys.argv[6]) if len(sys.argv) > 6 else 190_000_000
gcc = bool(int(sys.argv[7])) if len(sys.argv) > 7 else True
R0 = int(sys.argv[8]) if len(sys.argv) > 8 else 0          # replicates R0 .. R0+R-1 (a cell may be split over jobs)
rows, t0 = [], time.time()
for r in range(R0, R0 + R):
    seed = seed0 + 100_000 * K + 1000 * int(round(tv * 100)) + r
    res = h19.run_rep_h19(fam, K, tv, seed, gcc_reps=gcc)
    for d in res:
        d["rep"] = r
    rows += res
    if (r - R0) % 5 == 4 or r == R0 + R - 1:
        pd.DataFrame(rows).to_csv(out, index=False)
        print(f"{fam} K={K} tv={tv} rep {r+1}/{R0+R} {time.time()-t0:.0f}s", flush=True)
print(f"e19 {fam} K={K} tv={tv} done {time.time()-t0:.0f}s", flush=True)

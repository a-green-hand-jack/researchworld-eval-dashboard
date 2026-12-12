"""E20 (Brief rev. 9, H20): the default D = E-rq against E-none, E-mq, GCC and the H19 rule on one fresh synthetic cell. Protocol: results/h20_protocol.md.
Usage: e20_h20.py PART(A|B1|B2|B3) FAMILY K TV OUT.csv.gz [R=100] [R0=0] [GCC_REPS=1]
Seed of replicate rep: PARTS[part].seed0 + 100_000 K + 1000 round(100 TV) + rep (A 200_000_000, B1 210M, B2 220M, B3 230M); streams as H19 (data seed, null/volume seed+1, validation bootstrap seed+19, oracle seed+2)."""
import sys, time, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pandas as pd
from compconf import h20

part, fam, K, tv, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
R = int(sys.argv[6]) if len(sys.argv) > 6 else 100
R0 = int(sys.argv[7]) if len(sys.argv) > 7 else 0
gcc = bool(int(sys.argv[8])) if len(sys.argv) > 8 else True
assert fam in h20.FAMILY[part], (part, fam)
seed0 = h20.PARTS[part]["seed0"]
rows, t0 = [], time.time()
for r in range(R0, R0 + R):
    seed = seed0 + 100_000 * K + 1000 * int(round(tv * 100)) + r
    res = h20.run_rep_h20(part, fam, K, tv, seed, gcc_reps=gcc)
    for d in res:
        d["rep"] = r
    rows += res
    if (r - R0) % 5 == 4 or r == R0 + R - 1:
        pd.DataFrame(rows).to_csv(out, index=False)
        print(f"{part} {fam} K={K} tv={tv} rep {r+1}/{R0+R} {time.time()-t0:.0f}s", flush=True)
print(f"e20 {part} {fam} K={K} tv={tv} done {time.time()-t0:.0f}s", flush=True)

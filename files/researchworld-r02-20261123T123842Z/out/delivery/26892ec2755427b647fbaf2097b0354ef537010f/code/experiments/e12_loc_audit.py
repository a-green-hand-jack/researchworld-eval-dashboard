"""E12 bug audit of the locally normalised score: pure scale family `pscale` (additive tangent noise with sd a log-linear function
of p-hat features), oracle predictor. Usage: e12_loc_audit.py OUT.csv.gz [R]. Seeds 60_000_000 + 100_000 K + rep."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pandas as pd
from compconf import factorial
out = sys.argv[1]; R = int(sys.argv[2]) if len(sys.argv) > 2 else 100
rows = []
for K in (3, 10):
    for r in range(R):
        res = factorial.run_rep_fact("pscale", K, 0.0, 60_000_000 + 100_000 * K + r, par=0.1, variants=("orc",), nvol=0,
                                     scales=("none", "loc", "xa2", "orc"), mcls=False)
        for d in res: d["rep"] = r
        rows += res
    print(f"audit K={K} done", flush=True)
pd.DataFrame(rows).to_csv(out, index=False)
print("HUTIAN_WAKE: e12 audit done", flush=True)

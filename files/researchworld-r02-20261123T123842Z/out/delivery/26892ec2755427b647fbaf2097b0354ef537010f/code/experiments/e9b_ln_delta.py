"""E9b: does the zero-replacement delta explain the Aitchison gap at logistic-normal K=10 (oracle predictor)? Usage: e9b_ln_delta.py OUT.csv.gz [R]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pandas as pd
from compconf import runner
out = sys.argv[1]; R = int(sys.argv[2]) if len(sys.argv) > 2 else 40
rows = []
for delta in (1e-10, 1e-8, 1e-6, 1e-4, 1e-2):
    for r in range(R):
        res = runner.run_rep("ln", 10, 0.10, 40_000_000 + r, oracle=True, delta=delta, grid=False, mondrian=False, volume=False, foils=False)
        for d in res: d.update(rep=r, delta=delta)
        rows += res
    print("delta", delta, flush=True)
pd.DataFrame(rows).to_csv(out, index=False)

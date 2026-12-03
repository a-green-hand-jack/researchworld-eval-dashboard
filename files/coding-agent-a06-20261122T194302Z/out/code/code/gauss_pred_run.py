"""Gaussian-maximum prediction of the mean selection gap (H2c) for real worlds. usage: python gauss_pred_run.py OUT.csv world..."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
from run_experiments import make_world
from simlib import gauss_pred
rows = []
for key in sys.argv[2:]:
    w = make_world(key)
    for n in [50, 100, 200, 400]:
        for m in [2, 5, 15, 45, 90]:
            rows.append(dict(world=key, n=n, m=m, pred=100 * gauss_pred(w, n, m, np.random.default_rng(5 + n + m), nC=300 if m < 90 else 1, nD=400 if m < 90 else 20000)))
pd.DataFrame(rows).to_csv(sys.argv[1], index=False); print(pd.DataFrame(rows).round(2).to_string())

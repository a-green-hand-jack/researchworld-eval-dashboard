"""E3: bias of the worst-slab-coverage estimator for perfectly calibrated indicators (Bernoulli(0.9) independent of x)."""
import os, sys
import numpy as np, pandas as pd
from cpcomp import wsc, rand_dirs
rng = np.random.default_rng(20261124)
rows = []
for p in (1, 5):
    for n in (200, 500, 1000, 2000, 5000, 20000):
        for r in range(300):
            X = rng.uniform(-1, 1, size=(n, p)); c = rng.uniform(size=n) < 0.9
            rows.append(dict(p=p, n_test=n, rep=r, wsc=wsc(c, X, rand_dirs(rng, p, 100))))
pd.DataFrame(rows).to_csv(sys.argv[1], index=False)

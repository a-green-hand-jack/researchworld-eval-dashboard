"""Summary statistics of the synthetic DGPs (fraction of exact zeros, rmse of the mean composition) -> results/dgp_stats.csv"""
import sys, numpy as np, pandas as pd
from cpcomp import *
rng = np.random.default_rng(4242); rows = []
for D in (3, 5):
    for ws in (0, 1, 2):
        W = World(D, ws); x = draw_x(rng, 20000, 5); m = W.mean_comp(x)
        for noise in NOISES:
            for het in (0, 1):
                y = gen_y(W, x, noise, het, rng)
                rows.append(dict(D=D, world=ws, noise=noise, het=het, zero_frac=(y == 0).mean(), lt1e6_frac=(y < 1e-6).mean(), rmse=np.sqrt(((y - m) ** 2).sum(1)).mean(),
                                 med_min=np.median(y.min(1)), maxcomp_med=np.median(m.max(1))))
pd.DataFrame(rows).to_csv(sys.argv[1], index=False)

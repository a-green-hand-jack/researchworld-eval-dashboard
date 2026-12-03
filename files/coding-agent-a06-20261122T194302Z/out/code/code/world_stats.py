"""Descriptive statistics of the cached outcome matrices -> results/tables/world_stats.csv, factor_means.csv"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
from run_experiments import make_world
rows = []; fm = []
for key in sys.argv[2:]:
    w = make_world(key); Y = w.Y; th = w.theta
    C = np.corrcoef(Y.T.astype(float)); iu = np.triu_indices(Y.shape[1], 1)
    d = th.reshape(5, 6, 3)
    rows.append(dict(world=key, N=Y.shape[0], K=Y.shape[1], mean_acc=100 * th.mean(), theta_sd=100 * th.std(ddof=1), theta_min=100 * th.min(), theta_max=100 * th.max(),
                     mean_corr=C[iu].mean(), median_corr=np.median(C[iu]), oracle_any=100 * Y.max(1).mean(), default_acc=100 * th[0], best_cfg=int(th.argmax()),
                     demo_range=100 * (d.mean((1, 2)).max() - d.mean((1, 2)).min()), instr_range=100 * (d.mean((0, 2)).max() - d.mean((0, 2)).min()),
                     lead_range=100 * (d.mean((0, 1)).max() - d.mean((0, 1)).min())))
pd.DataFrame(rows).to_csv(sys.argv[1], index=False); print(pd.DataFrame(rows).round(3).T)

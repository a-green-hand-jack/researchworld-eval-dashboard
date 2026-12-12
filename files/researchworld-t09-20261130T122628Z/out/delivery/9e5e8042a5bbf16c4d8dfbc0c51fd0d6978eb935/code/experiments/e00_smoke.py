import sys, time
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np, pandas as pd
from gatesim.runner import *
cache = Cache()
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
for mech in [dict(kind='lin_frac'), dict(kind='sat_frac', kappa=3.0), dict(kind='market')]:
    cfg = dict(graph=dict(kind='er', n=2000, d=10, seed=1), design=dict(type='bern', p=0.5), mech=mech, sigma=1.0, rho=0.0, R=100, seed=0)
    t = time.time(); res = run_cell(cfg, cache); print(mech, round(time.time() - t, 1), 's', res['meta'])
    df = pd.DataFrame(summarise(res, cfg))
    print(df[['estimator','n_def','bias','sd','rmse','rmse_se','bias1','bias0','sign_ok','cover_se_hc','cover_se_cl','width_se_hc']].round(3).to_string())

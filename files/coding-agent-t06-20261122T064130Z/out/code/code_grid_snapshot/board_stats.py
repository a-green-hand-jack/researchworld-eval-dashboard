"""Descriptive statistics of each leaderboard's comparison data -> results/agg/board_stats.csv"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"
import sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import leaderboards as L, bt, run_all

AGG = os.environ.get('BT_AGG', '/work/results/agg')
ids = ['arena55k', 'arena140k', 'webdev', 'arena6', 'mtb_human', 'mtb_gpt4', 'arena50k_human', 'nba_all'] + ['arena50k_' + j for j in run_all.JUDGES] + [f'nba_{s}' for s in run_all.SEASONS]
rows = []
for bid in ids:
    b, lam, cl, meta = L.get_board(bid)
    obs = b.C.sum(1) > 0
    w = bt.fit(b, lam=lam)
    p = bt.sigmoid(b.X @ w)
    N = b.C.sum()
    # share of comparisons whose outcome was the model-predicted favourite (decisive comparisons only)
    dec = b.C[:, 0] + b.C[:, 2]
    fav_a = p >= 0.5
    agree = (b.C[fav_a, 0].sum() + b.C[~fav_a, 2].sum()) / dec.sum()
    rows.append(dict(board=bid, design=meta['design'], n=int(N), M=b.M, n_pairs_observed=int(obs.sum()), n_pairs_possible=b.M * (b.M - 1) // 2 if not b.use_gamma else int(obs.sum()),
                     tie_share=float(b.C[:, 1].sum() / N), fav_win_rate=float(agree), spread_theta_sd=float(np.std(w[:b.M])), n_clusters=0 if b.clusters is None else b.clusters.shape[0]))
    print(rows[-1]['board'], rows[-1]['n'], rows[-1]['M'], round(rows[-1]['tie_share'], 3), round(rows[-1]['fav_win_rate'], 3), flush=True)
os.makedirs(AGG, exist_ok=True)
pd.DataFrame(rows).to_csv(f'{AGG}/board_stats.csv', index=False)

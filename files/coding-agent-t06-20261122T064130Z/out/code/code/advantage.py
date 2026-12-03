"""Adversarial advantage: for the top-1 event of each main board, how many *random* drops / relabels (same operation) are needed
before the event happens in at least half of R random draws?  Compared with the certified optimised budget.
usage: python advantage.py -> results/agg/advantage.csv"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"
import sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bt, analysis as an, leaderboards as L
from aggregate import MAIN, TOP1_EVENTS

AGG = os.environ.get('BT_AGG', '/work/results/agg')
R = 40
orig = pd.read_csv(f'{AGG}/orig_all.csv', keep_default_na=False, na_values=[''])
rows = []
for bid in MAIN:
    board, lam, cl, meta = L.get_board(bid)
    w = bt.fit(board, lam=lam)
    for op in ('drop', 'relabel'):
        o = orig[(orig.board == bid) & (orig.op == op) & orig.event.isin(TOP1_EVENTS)].sort_values('k_ub').iloc[0]
        i, j, kbar = int(o.i), int(o.j), int(o.k_ub)
        rng = np.random.default_rng(an.seed_seq(bid, 'advantage_' + op))
        found = np.nan; hit_at = {}
        m = 1
        while kbar * m <= board.n // 2:
            k = kbar * m
            hits = 0
            for _ in range(R):
                C2 = an.random_modify(board, op, k, rng)
                ww = bt.fit(board, C2, lam=lam, x0=w)
                hits += int(ww[i] - ww[j] < -1e-9)
            hit_at[m] = hits / R
            if hits / R >= 0.5 and np.isnan(found):
                found = k
                break
            m *= 2
        rows.append(dict(board=bid, op=op, i=i, j=j, k_cert=kbar, n=board.n, k_rand50=found, ratio=found / kbar if np.isfinite(found) else np.nan,
                         max_mult_tried=max(hit_at) if hit_at else np.nan, hit_at_max=hit_at[max(hit_at)] if hit_at else np.nan, R=R))
        print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(f'{AGG}/advantage.csv', index=False)

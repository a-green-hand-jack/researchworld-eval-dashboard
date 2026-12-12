"""How much slack could the certified bound have? Re-run the adaptive search with other batch fractions and measure
the best k found against the default (batch_frac=0.5). usage: python slack_check.py board_id ..."""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"
import sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bt, analysis as an, leaderboards as L

AGG = os.environ.get('BT_AGG', '/work/results/agg')
rows = []
for bid in sys.argv[1:]:
    board, lam, cl, meta = L.get_board(bid)
    w = bt.fit(board, lam=lam); o = bt.ranking(w, board.M)
    for ev, r1, r2 in an.target_pairs(board.M, 10):
        i, j = int(o[r1 - 1]), int(o[r2 - 1])
        for op in an.OPS:
            base = bt.attack_pair(board, i, j, op, lam=lam, w0=w)['k_ub']
            alt = [bt.attack_pair(board, i, j, op, lam=lam, w0=w, batch_frac=f)['k_ub'] for f in (0.1, 0.25, 0.9)]
            rows.append(dict(board=bid, event=ev, op=op, k_default=base, k_best_alt=min(alt), improved=int(min(alt) < base)))
    print(bid, 'done', flush=True)
d = pd.DataFrame(rows)
d['rel_gain'] = (d.k_default - d.k_best_alt) / d.k_default
d.to_csv(f'{AGG}/slack_check.csv', index=False)
print(d.groupby(['board', 'op']).agg(frac_improved=('improved', 'mean'), max_rel_gain=('rel_gain', 'max'), mean_rel_gain=('rel_gain', 'mean')).reset_index())

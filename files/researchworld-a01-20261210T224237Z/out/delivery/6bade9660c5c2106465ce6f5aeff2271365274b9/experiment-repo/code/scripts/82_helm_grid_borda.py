"""C8 ties/eps: exact Borda on HELM with the real score grid (a task gain of eps_t = 1/n_q buys a strict win; initial ties stay ties) vs the infimum semantics.
python3 code/scripts/82_helm_grid_borda.py OUTFILE.csv"""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import unit_weights; from rankrules import *
H = load_helm_board(DATA + '/helm/v1.13.0'); rows = []
for p in range(H.n):
    for unit in ('raw', 'sd', 'hr'):
        w = unit_weights(H, unit, np.array([p]))[0]
        ci, di, _ = solve_borda(H.S, p, w, U=H.U); cg, dg, ig = solve_borda(H.S, p, w, U=H.U, eps=H.eps)
        rows.append(dict(target=p, unit=unit, cost_inf=ci, cost_grid=cg, status_grid=ig['status'], breadth_inf=int((np.nan_to_num(di) > 1e-9).sum()), breadth_grid=int((np.nan_to_num(dg) > 1e-9).sum())))
    if p % 10 == 0: print(p, flush=True)
pd.DataFrame(rows).to_csv(sys.argv[1], index=False); print('HUTIAN_WAKE: helm grid borda done', flush=True)

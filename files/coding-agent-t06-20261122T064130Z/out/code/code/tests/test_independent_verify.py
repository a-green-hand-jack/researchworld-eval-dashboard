"""Independent verification (scipy L-BFGS on the expanded likelihood, not the Newton solver used in the search) of the *static* certificates
of every positional cell of the 12 main boards, using the k_static values stored in results/agg/orig_all.csv.
For each cell: the set of the k_static first-order-best units must flip the pair under the independent fit, and k_static-1 units must not."""
import os, sys, numpy as np, pandas as pd
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"
sys.path.insert(0, '/work/code')
import bt, leaderboards as L
from scipy.optimize import minimize
from aggregate import MAIN

AGG = os.environ.get('BT_AGG', '/work/results/agg')
orig = pd.read_csv(f'{AGG}/orig_all.csv', keep_default_na=False, na_values=[''])

def indep_fit(board, C, lam):
    S = C[:, 0] + .5 * C[:, 1]; N = C.sum(1)
    def f(x):
        eta = board.X @ x
        return -(np.sum(-S * np.logaddexp(0, -eta) - (N - S) * np.logaddexp(0, eta)) - 0.5 * lam * np.sum(x[:board.M] ** 2))
    def g(x):
        p = bt.sigmoid(board.X @ x)
        gr = -(board.X.T @ (S - N * p)); gr[:board.M] += lam * x[:board.M]; return gr
    return minimize(f, np.zeros(board.P), jac=g, method='L-BFGS-B', options=dict(maxiter=5000, ftol=1e-15, gtol=1e-9)).x

tot = ok = ok_minus = 0
for bid in MAIN:
    board, lam, cl, meta = L.get_board(bid)
    w = bt.fit(board, lam=lam); Hinv = np.linalg.inv(bt.hessian(board, w, lam=lam))
    o = orig[(orig.board == bid) & np.isfinite(orig.k_static)]
    for _, r in o.iterrows():
        i, j, op, k = int(r.i), int(r.j), r.op, int(r.k_static)
        gain, cap, desc = bt.unit_gains(board, w, Hinv, i, j, board.C, op)
        idx, cnt = bt.select_top(gain, cap, k)
        x = indep_fit(board, bt.apply_units(board.C, op, desc[idx], cnt), lam)
        flips = x[i] - x[j] < -1e-9
        idx1, cnt1 = bt.select_top(gain, cap, k - 1)
        x1 = indep_fit(board, bt.apply_units(board.C, op, desc[idx1], cnt1), lam) if k > 1 else w
        flips1 = x1[i] - x1[j] < -1e-9
        tot += 1; ok += int(flips); ok_minus += int(not flips1)
    print(bid, 'cells so far', tot, 'static flips', ok, 'k-1 does not flip', ok_minus, flush=True)
print('TOTAL cells %d: static certificate flips under independent fit in %d; k-1 does not flip in %d' % (tot, ok, ok_minus))

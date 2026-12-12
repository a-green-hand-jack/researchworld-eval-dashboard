"""Null / synthetic / independent-verification checks (all synthetic or label-shuffled data are labelled as such)."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/work/code')
import bt, data, leaderboards as L, analysis as an
from scipy.optimize import minimize
from scipy.stats import kendalltau

out = []
def say(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True)

# ---- 1. independent verification of certified attacks: refit with scipy L-BFGS on the expanded (type, outcome) likelihood
say('== 1. independent exact-refit verification (scipy L-BFGS) of certified attacks on mtb_human and arena6 ==')
for bid in ['mtb_human', 'arena6', 'nba_2015']:
    board, lam, cl, meta = L.get_board(bid)
    w = bt.fit(board, lam=lam); o = bt.ranking(w, board.M)
    Hinv = np.linalg.inv(bt.hessian(board, w, lam=lam))
    for r in [1, 2, 3]:
        i, j = o[r - 1], o[r]
        for op in ['drop', 'relabel', 'insert']:
            res = bt.attack_pair(board, i, j, op, lam=lam, w0=w)
            k = int(res['k_static']) if np.isfinite(res['k_static']) else None
            if k is None: say(bid, r, op, 'static infinite'); continue
            gain, cap, desc = bt.unit_gains(board, w, Hinv, i, j, board.C, op)
            idx, cnt = bt.select_top(gain, cap, k)
            C2 = bt.apply_units(board.C, op, desc[idx], cnt)
            def nll(x):
                eta = board.X @ x
                S = C2[:, 0] + .5 * C2[:, 1]; N = C2.sum(1)
                return -(np.sum(-S * np.logaddexp(0, -eta) - (N - S) * np.logaddexp(0, eta)) - 0.5 * lam * np.sum(x[:board.M] ** 2))
            sol = minimize(nll, np.zeros(board.P), method='L-BFGS-B', options=dict(maxiter=2000, ftol=1e-15, gtol=1e-10))
            flipped = sol.x[i] < sol.x[j]
            # and one fewer unit must NOT be a flip by the same ordering (minimality along the static path)
            idx1, cnt1 = bt.select_top(gain, cap, k - 1)
            C1 = bt.apply_units(board.C, op, desc[idx1], cnt1) if k > 1 else board.C
            w1 = bt.fit(board, C1, lam=lam)
            say(bid, 'rank', r, op, 'k_static', k, 'independent refit flips:', bool(flipped), '| k-1 flips:', bool(w1[i] < w1[j] - 1e-9))

# ---- 2. label-shuffled null: split-half rank correlation must be ~0 at each size.
# Null construction: keep who-plays-whom and the outcome marginal (win/tie share), permute outcomes across comparisons,
# then replace each y by 1-y with prob 1/2 (outcome symmetrisation in the canonical orientation) so that all thetas are exactly 0.
say('== 2. shuffled-label null (outcomes permuted and symmetrised): split-half tau, mean over 10 null datasets x 50 splits ==')
for bid in ['arena55k', 'arena55k_n3355_s0', 'mtb_human', 'mtb_gpt4', 'nba_2015']:
    board, lam, cl, meta = L.get_board(bid)
    rows = []
    for t in range(board.T):
        for y in range(3):
            rows += [(board.A[t], board.B[t], bt.Y_VALUES[y])] * int(board.C[t, y])
    rows = np.array(rows)
    taus = []
    for rep in range(10):
        rng = np.random.default_rng(100 + rep)
        yy = rng.permutation(rows[:, 2]); flip = rng.random(len(yy)) < 0.5
        a = rows[:, 0].astype(int); b = rows[:, 1].astype(int); yy = np.where(flip, 1 - yy, yy)   # symmetrise outcomes within the canonical orientation
        df = pd.DataFrame(dict(a=[board.names[x] for x in a], b=[board.names[x] for x in b], y=yy))
        nb = bt.board_from_comparisons(df, names=board.names)
        taus.append(an.split_half(nb, lam, bid + '_null%d' % rep, S=50).tau.mean())
    real = an.split_half(board, lam, bid, S=100)
    say(bid, 'n=%d M=%d' % (nb.n, nb.M), 'null tau mean %.3f (SE over null datasets %.3f)' % (np.mean(taus), np.std(taus, ddof=1) / np.sqrt(len(taus))), '| real-data tau mean %.3f' % real.tau.mean())

# ---- 3. synthetic BT data (SYNTHETIC): SE calibration and the k* law
say('== 3. synthetic BT data: Hessian SE vs parametric bootstrap SD; leverage law gap/(k se^2) ==')
rng = np.random.default_rng(3)
for M, n in [(10, 5000), (30, 20000), (60, 60000)]:
    th = np.sort(rng.normal(0, 0.6, M))[::-1]
    a = rng.integers(0, M, 4 * n); b = rng.integers(0, M, 4 * n); k_ = a != b; a, b = a[k_][:n], b[k_][:n]
    y = (rng.random(n) < bt.sigmoid(th[a] - th[b])).astype(float)
    df = pd.DataFrame(dict(a=a.astype(str), b=b.astype(str), y=y)); names = [str(i) for i in range(M)]
    board = bt.board_from_comparisons(df, names=names)
    w = bt.fit(board); Hinv = np.linalg.inv(bt.hessian(board, w))
    # parametric bootstrap from the fitted model, same design
    sds = []
    gaps = []
    for r in range(100):
        yb = (rng.random(n) < bt.sigmoid(w[a] - w[b])).astype(float)
        bb = bt.board_from_comparisons(pd.DataFrame(dict(a=a.astype(str), b=b.astype(str), y=yb)), names=names)
        gaps.append(bt.fit(bb))
    gaps = np.array(gaps)
    o = bt.ranking(w, M)
    ratios = []; lev = []
    for r in range(1, min(8, M - 1)):
        i, j = o[r - 1], o[r]
        ratios.append(np.std(gaps[:, i] - gaps[:, j], ddof=1) / bt.se_gap(Hinv, i, j))
        for op in ['drop', 'insert', 'relabel']:
            res = bt.attack_pair(board, i, j, op, w0=w)
            lev.append((op, (w[i] - w[j]) / (res['k_ub'] * bt.se_gap(Hinv, i, j) ** 2)))
    lv = pd.DataFrame(lev, columns=['op', 'lev']).groupby('op').lev.median().round(3).to_dict()
    say('M=%d n=%d: bootstrap-SD / Hessian-SE ratio, mean over adjacent pairs = %.3f' % (M, n, np.mean(ratios)), '| median leverage', lv)

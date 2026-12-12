"""Second, harder brute-force comparison (larger counts, k up to 9 / 5 for relabel). Reuses brute() from test_bruteforce.py."""
import sys, numpy as np, time
sys.path.insert(0, '/work/code')
src = open('/work/code/tests/test_bruteforce.py').read().split("rng = np.random.default_rng(1)")[0]
exec(src)
rng = np.random.default_rng(7); A, B = np.triu_indices(3, 1)
rows = []; t0 = time.time()
for inst in range(10):
    C = rng.integers(3, 9, size=(3, 3)).astype(float); C[:, 0] += rng.integers(2, 10, 3); C[0, 2] += rng.integers(0, 8)
    board = bt.Board(['a', 'b', 'c'], A, B, np.zeros(3), C)
    w = bt.fit(board, lam=1e-3); o = bt.ranking(w, 3); i, j = o[0], o[1]
    for op, cap in [('drop', 9), ('insert', 9), ('relabel', 5)]:
        r = bt.attack_pair(board, i, j, op, lam=1e-3)
        if r['k_ub'] > cap: print(inst, op, 'ub', r['k_ub'], '> brute cap', cap, '(skipped)'); continue
        kb = brute(board, i, j, op, 1e-3, kmax=int(r['k_ub']))
        rows.append((inst, op, r['k_ub'], kb)); print(inst, op, 'n=%d' % board.n, 'ub', r['k_ub'], 'brute min', kb, 'static', r['k_static'], 'adaptive', r['k_adaptive'], flush=True)
print('tight %d / %d' % (sum(r[2] == r[3] for r in rows), len(rows)), 'time %.0fs' % (time.time() - t0))

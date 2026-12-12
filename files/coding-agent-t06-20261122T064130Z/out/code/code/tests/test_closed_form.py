"""Known-answer tests: two models, closed-form minimum number of modifications."""
import sys, numpy as np
sys.path.insert(0, '/work/code')
import bt

def two_model(w, l, t=0):
    return bt.Board(['x', 'y'], np.array([0]), np.array([1]), np.array([0.]), np.array([[w, t, l]], float))

ok = True
for (w, l) in [(30, 20), (101, 100), (500, 300), (12, 3), (1000, 990)]:
    b = two_model(w, l)
    exp = {'drop': w - l + 1, 'relabel': (w - l) // 2 + 1, 'insert': w - l + 1}
    for op in exp:
        r = bt.attack_pair(b, 0, 1, op)
        good = (r['k_ub'] == exp[op])
        ok &= good
        print(w, l, op, 'expected', exp[op], 'got', r['k_ub'], 'static', r['k_static'], 'adaptive', r['k_adaptive'], 'OK' if good else 'FAIL')
# gradient ~ 0 at the fit on a random 6-model problem
rng = np.random.default_rng(0)
A, B = np.triu_indices(6, 1)
C = rng.integers(5, 60, size=(len(A), 3)).astype(float)
b = bt.Board([str(i) for i in range(6)], A, B, np.zeros(len(A)), C)
w = bt.fit(b, lam=1e-3)
p = bt.sigmoid(b.X @ w); g = b.X.T @ ((C[:, 0] + .5 * C[:, 1]) - C.sum(1) * p) - 1e-3 * w
print('max |grad| at fit', np.abs(g).max()); ok &= np.abs(g).max() < 1e-7
print('ALL OK' if ok else 'SOME FAILED')

"""Sanity tests: python3 code/tests/test_lib.py"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
from lib.fa import fa_em, predict
from lib.selectors import greedy_emp, greedy_fa_opt, design_value

rng = np.random.default_rng(1)
n, N, r = 80, 12, 2
W = rng.normal(size=(N, r)); z = rng.normal(size=(n, r))
X = z @ W.T + 0.5 * rng.normal(size=(n, N)); X = (X - X.mean(0)) / X.std(0)
obs = rng.random((n, N)) > 0.2
fa = fa_em(np.where(obs, X, np.nan), 2)

def emp_err(S):
    T = [t for t in range(N) if t not in S]
    P = predict(fa, S, X[:, S])
    return ((np.where(obs, X - P, 0)[:, T]) ** 2).sum() / obs[:, T].sum()

# greedy_emp's chosen first benchmark must minimise brute-force error among all singletons
S = greedy_emp(fa, X, obs, 3)
best1 = int(np.argmin([emp_err([j]) for j in range(N)]))
assert S[0] == best1, (S, best1)
# second and third step likewise (greedy conditional on previous picks)
for step in (1, 2):
    cand = [j for j in range(N) if j not in S[:step]]
    bj = cand[int(np.argmin([emp_err(S[:step] + [j]) for j in cand]))]
    assert S[step] == bj, (step, S, bj)
# model-based design value is monotone decreasing along the greedy order
Sf = greedy_fa_opt(fa, 6)
v = [design_value(fa, Sf[:k]) for k in range(1, 7)]
assert all(a >= b - 1e-12 for a, b in zip(v, v[1:])), v
# restricted candidates / targets: brute-force check of the first two picks
T0 = np.zeros(N, bool); T0[[1, 4, 7]] = True; cand = ~T0
def emp_err_T(S, tm):
    T = [t for t in range(N) if tm[t] and t not in S]
    P = predict(fa, S, X[:, S])
    return ((np.where(obs, X - P, 0)[:, T]) ** 2).sum() / obs[:, T].sum()
S = greedy_emp(fa, X, obs, 2, cand=cand, tmask=cand)
assert not any(T0[j] for j in S)
c = [j for j in range(N) if cand[j]]
assert S[0] == c[int(np.argmin([emp_err_T([j], cand) for j in c]))]
c2 = [j for j in c if j != S[0]]
assert S[1] == c2[int(np.argmin([emp_err_T([S[0], j], cand) for j in c2]))]
So = greedy_emp(fa, X, obs, 1, cand=cand, tmask=T0)
assert So[0] == c[int(np.argmin([emp_err_T([j], T0) for j in c]))]
Sf = greedy_fa_opt(fa, 2, cand=cand, tmask=cand)
vals = [design_value(fa, [j], T=np.array([t for t in c if t != j])) for j in c]
assert Sf[0] == c[int(np.argmin(vals))]
print("ok")

"""Code-validation tests on a synthetic matrix (identities, not findings)."""
import sys, numpy as np
sys.path.insert(0, "/work/code")
from lib import *; from synth import *
X = gen_pop(48, 1500, tau=0.08, a=1.0, seed=1)
N = X.shape[1]; tot = X.sum(1)
def one(kind, param, n, reps, seed=0):
    gaps = []; cov = {m: [] for m in ["NAIVE", "SPLIT", "MTG", "MTV", "CF5"]}; w = []
    for r in range(reps):
        rng = np.random.default_rng(1000 + r); D = rng.choice(N, n, replace=False); Xd = X[:, D]; th = (tot - Xd.sum(1)) / (N - n)
        opt = make_opt(kind, param, rng); c, V = opt(Xd, rng); gaps.append(Xd[c].mean() - th[c])
        e, lo, hi = report_naive(Xd, c); cov["NAIVE"].append(lo <= th[c] <= hi)
        perm = rng.permutation(n); S, R = perm[:n // 2], perm[n // 2:]; cs, _ = opt(Xd[:, S], rng); lo, hi = wilson(Xd[cs, R].sum(), len(R)); cov["SPLIT"].append(lo <= th[cs] <= hi)
        e, lo, hi = report_mt(Xd, c, np.arange(48), rng); cov["MTG"].append(lo <= th[c] <= hi)
        e, lo, hi = report_mt(Xd, c, V, rng); cov["MTV"].append(lo <= th[c] <= hi)
    return np.mean(gaps), {k: np.mean(v) for k, v in cov.items() if v}
for kind, param in [("RS", 1), ("RS", 48), ("CA", 0)]:
    print(kind, param, one(kind, param, 100, 400))
# identity: RS(48) -> V is the whole grid, so MT-V == MT-G given the same multiplier draws
rng = np.random.default_rng(0); Xd = X[:, rng.choice(N, 100, replace=False)]; opt = RS(48, rng); c, V = opt(Xd, rng)
r1 = np.random.default_rng(5); r2 = np.random.default_rng(5)
print("MTV==MTG identity:", report_mt(Xd, c, V, r1) == report_mt(Xd, c, np.arange(48), r2))

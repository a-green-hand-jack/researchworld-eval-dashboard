"""Checks of the arm-S machinery.  python -I code/tests/test_select.py
 1. Surrogate.loss (batch criterion used by the effort-matched control) equals a brute-force ridge fit + plug-in on a random matrix.
 2. The criterion of the greedy path's chosen item (step 1, 2) is the minimum of Surrogate.loss over all candidates (greedy_s3 uses the same criterion).
 3. random_subsets returns n distinct items per row, and every item is hit with frequency ~ n/N."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from bpred import select as S
from bpred.predict import item_features

rng = np.random.default_rng(1)
Ms, N = 60, 120
A = (rng.random((Ms, N)) < 1 / (1 + np.exp(-(rng.normal(size=(Ms, 1)) * 1.5 + rng.normal(size=(1, N)))))).astype(np.float32)
cut = 0.67; sur = S.Surrogate(A, cut)
# 1. brute force
order = np.argsort(A.mean(1), kind="stable"); nf = int(round(cut * Ms)); F, V = order[:nf], order[nf:]
Phi = item_features(A[F], S.KFEAT); pen = np.full(Phi.shape[1], S.LAM); pen[0] = 1e-3
sub = np.sort(rng.choice(N, 15, replace=False))
beta = np.linalg.solve(Phi[sub].T @ Phi[sub] + np.diag(pen), Phi[sub].T @ A[V][:, sub].T.astype(np.float64))
rest = np.setdiff1d(np.arange(N), sub)
est = (A[V][:, sub].sum(1) + (Phi[rest] @ beta).sum(0)) / N
brute = ((est - A[V].mean(1)) ** 2).mean()
fast = sur.loss(sub[None])[0]
assert abs(brute - fast) < 1e-6 * max(brute, 1e-9) + 1e-9, (brute, fast)
# 2. greedy path = argmin of the same criterion at each of the first two steps
path = S.greedy_s3(A, 2, cut)
L1 = sur.loss(np.arange(N)[:, None]); assert int(np.argmin(L1)) == path[0]
cands = np.setdiff1d(np.arange(N), [path[0]])
L2 = sur.loss(np.stack([np.full(len(cands), path[0]), cands], 1)); assert cands[int(np.argmin(L2))] == path[1]
# 3. sampler
idx = S.random_subsets(N, 30, 4000, rng)
assert all(len(set(r.tolist())) == 30 for r in idx[:500])
freq = np.bincount(idx.ravel(), minlength=N) / len(idx)
assert abs(freq.mean() - 30 / N) < 1e-9 and freq.max() < 30 / N + 0.05 and freq.min() > 30 / N - 0.05, (freq.min(), freq.max())
assert S.n_candidates(10, 3) == 10 + 9 + 8
print("test_select: ok")

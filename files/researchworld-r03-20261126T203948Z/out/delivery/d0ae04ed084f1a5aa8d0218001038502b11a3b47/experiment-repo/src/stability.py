"""Stability of the A-optimal short list S across bootstrap histories (families resampled with replacement), target = all columns.
Per k: mean pairwise Jaccard of S_k across resamples vs the random-set expectation, and per-column selection frequency (stable list = frequency >= 0.5).
usage: python -m src.stability MATRIX RANK OUT_DIR [--B 100]"""
import sys, os, argparse, itertools
import numpy as np, pandas as pd
from . import fa, design
from .protocol import load_matrix

ap = argparse.ArgumentParser(); ap.add_argument('matrix'); ap.add_argument('rank', type=int); ap.add_argument('out'); ap.add_argument('--B', type=int, default=100)
a = ap.parse_args()
X, meta = load_matrix(a.matrix); V = X.values; cols = np.array(X.columns); N = V.shape[1]; fam = np.array(meta.family)
fams = np.unique(fam); rng = np.random.default_rng(0)
KS = [k for k in (3, 5, 8, 12, 16, 24) if k < N - 5]
sets = {k: [] for k in KS}
for b in range(a.B):
    pick = rng.choice(fams, len(fams)); rows = np.concatenate([np.where(fam == f)[0] for f in pick])
    Z, mk, mu, sd = fa.standardise(V[rows]); W, psi = fa.fit_fa(Z, mk, a.rank, n_iter=100)
    order = design.order_greedy_A(W, psi, list(range(N)), list(range(N)), kmax=max(KS))
    for k in KS: sets[k].append(frozenset(order[:k]))
rows, freq = [], []
for k in KS:
    J = [len(x & y) / len(x | y) for x, y in itertools.combinations(sets[k], 2)]
    # random-set Jaccard expectation for size-k subsets of N columns (hypergeometric overlap)
    ov = np.array([m for m in range(k + 1)]); from scipy.stats import hypergeom
    pm = hypergeom.pmf(ov, N, k, k); rj = float((pm * ov / (2 * k - ov)).sum())
    cnt = np.zeros(N)
    for s in sets[k]:
        for j in s: cnt[j] += 1
    rows.append(dict(matrix=a.matrix, rank=a.rank, k=k, B=a.B, mean_jaccard=float(np.mean(J)), q10_jaccard=float(np.percentile(J, 10)), q90_jaccard=float(np.percentile(J, 90)),
                     random_jaccard=rj, n_stable_cols=int((cnt / a.B >= 0.5).sum()), n_cols_ever_chosen=int((cnt > 0).sum())))
    for j in np.argsort(-cnt)[:max(k, 10)]: freq.append(dict(matrix=a.matrix, k=k, column=cols[j], frequency=float(cnt[j] / a.B)))
os.makedirs(a.out, exist_ok=True)
tag = a.matrix.replace(':', '_')
pd.DataFrame(rows).to_csv(os.path.join(a.out, f'stability_{tag}.csv'), index=False); pd.DataFrame(freq).to_csv(os.path.join(a.out, f'stability_columns_{tag}.csv'), index=False)
print(pd.DataFrame(rows).round(3).to_string())

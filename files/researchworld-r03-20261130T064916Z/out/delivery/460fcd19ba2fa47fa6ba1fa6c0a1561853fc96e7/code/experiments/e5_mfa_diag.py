"""E5 diagnostic: does the mixture (MFAShared) get selected, and does a forced K=2,3 help?  Block A, same split seeds as E1; random observed sets (20 draws per k).
usage: python3 experiments/e5_mfa_diag.py <first_split> <last_split> <out.csv>"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from blocks import get_block
from infer import Preproc, FAInfer
from fa import MFAShared

s0, s1, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
B = get_block("A"); Braw = B["X"]; M, N = Braw.shape; rows = []
for sid in range(s0, s1):
    rng = np.random.default_rng(1000 + sid); p = rng.permutation(M); nt = int(round(0.2 * M)); te, hi = p[:nt], p[nt:]
    pre = Preproc("none").fit(Braw[hi]); Xh = pre.forward(Braw[hi]); Xt = pre.forward(Braw[te])
    fa = FAInfer(seed=1000 + sid, name="fa").prepare(Xh); r = fa.r_
    folds = np.array_split(np.random.default_rng(1000 + sid).permutation(len(hi)), 5)
    ms = {K: MFAShared(K, r, seed=1000 + sid).fit(Xh) for K in (1, 2, 3, 4)}
    ll = {K: np.concatenate([MFAShared(K, r, seed=1000 + sid).fit(Xh[np.setdiff1d(np.arange(len(hi)), f)]).loglik(Xh[f]) for f in folds]).mean() for K in (1, 2, 3, 4)}
    wk = {K: ms[K].w.round(2).tolist() for K in ms}
    r2 = np.random.default_rng(7 + sid)
    for k in (3, 8, 20):
        err = {K: [] for K in ms}
        for _ in range(20):
            S = sorted(r2.choice(N, k, replace=False)); T = np.setdiff1d(np.arange(N), S)
            for K in ms: err[K].append(((ms[K].predict(Xt[:, S], S)[:, T] - Xt[:, T]) ** 2).mean())
        rows.append(dict(split=sid, r=r, k=k, **{f"cvll_K{K}": ll[K] for K in ms}, **{f"mse_K{K}": np.mean(err[K]) for K in ms}, w2=str(wk[2]), w3=str(wk[3])))
    print("split", sid, {K: round(ll[K], 2) for K in ll}, flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)

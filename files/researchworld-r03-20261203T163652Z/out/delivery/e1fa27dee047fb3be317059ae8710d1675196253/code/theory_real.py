"""Check the factor-model k-curve on real score matrices.

usage: theory_real.py SUITE OUT_CSV [--folds 10] [--draws 40] [--seed 0]
For each family-grouped fold: fit FA(r) (EM, missing cells allowed) on the standardised training rows, then for random
benchmark sets S of every size k compute
  predicted = mean_{t not in S} psi_t + (1/|T|) tr[(I + W_S' Psi_S^-1 W_S)^-1 W_T' W_T]      (model-implied MSE, z-units)
  measured  = MSE of the FA posterior-mean predictor on the complete held-out rows, non-selected benchmarks
and the in-sample rank-r residual floor. One row per fold x r x k (averaged over the random draws).
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from lib import fa as FA, selectors as SEL, protocol as PT

ap = argparse.ArgumentParser()
ap.add_argument("suite"); ap.add_argument("out")
ap.add_argument("--data", default=os.path.join(os.path.dirname(__file__), "..", "data", "suites"))
ap.add_argument("--folds", type=int, default=10); ap.add_argument("--draws", type=int, default=40); ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--ranks", default="1,2,3,5"); a = ap.parse_args()
rng = np.random.default_rng(a.seed)
X = pd.read_csv(os.path.join(a.data, f"{a.suite}.csv"), index_col=0)
models = list(X.index); V = X.values.astype(float); N = V.shape[1]
groups = [m.split(" ")[0].split("-")[0] if a.suite.startswith("helm") else m.split("/")[0] for m in models]
complete = ~np.isnan(V).any(1)
folds = PT.make_folds(models, groups, complete, a.folds, rng)
ks = [k for k in PT.KS if k <= N - 2]
rows = []
for fi, (tr, te) in enumerate(folds):
    mu = np.nanmean(V[tr], 0); sd = np.nanstd(V[tr], 0) + 1e-9
    Ztr = (V[tr] - mu) / sd; Zte = (V[te] - mu) / sd
    for r in map(int, a.ranks.split(",")):
        if r > N // 2:
            continue
        fa = FA.fa_em(Ztr, r, n_iter=150)
        for k in ks:
            pred, meas = [], []
            for _ in range(a.draws):
                S = rng.permutation(N)[:k]; T = np.setdiff1d(np.arange(N), S)
                pred.append(fa["psi"][T].mean() + SEL.design_value(fa, S, T))
                P = FA.predict(fa, S, Zte[:, S])
                meas.append(((P - Zte)[:, T] ** 2).mean())
            rows.append(dict(suite=a.suite, fold=fi, r=r, k=k, predicted=np.mean(pred), measured=np.mean(meas),
                             n_test=len(te), floor_in_sample=float(fa["psi"].mean())))
    print(a.suite, fi + 1, len(folds), flush=True)
pd.DataFrame(rows).to_csv(a.out, index=False)

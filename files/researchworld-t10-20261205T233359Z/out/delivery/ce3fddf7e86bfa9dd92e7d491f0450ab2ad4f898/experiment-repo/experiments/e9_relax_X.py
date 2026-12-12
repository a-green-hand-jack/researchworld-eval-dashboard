"""E9: what the 'fixed predictor' constraint costs: mean of census income with a control that uses X (age, sex) beyond f.
CalPPI-X: cross-fitted HistGB g(X,f) fitted on L (K=5) + linear control f, tuned lambda.  Compared with PPI++ and CalPPI (h(f) only).
usage: e9_relax_X.py <dataset> <n> <N> <reps> -> results/e9_<dataset>_n<n>_N<N>.csv"""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calppi.paths import RESULTS
from calppi.data import load_ppi
from calppi.estimators import combine, sort_and_stats, C95
from sklearn.ensemble import HistGradientBoostingRegressor
from ppi_py import ppi_mean_ci

name, n, N, reps = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
d = load_ppi(name); Y, f, X = d["Y"].astype(float), d["Yhat"].astype(float), d["X"].astype(float)
M = len(Y); truth = Y.mean(); K = 5; rows = []
for r in range(reps):
    rng = np.random.default_rng([11, n, N, r])
    p = rng.choice(M, n + N, replace=False); L, U = p[:n], p[n:]
    fL, YL, fU = f[L], Y[L], f[U]
    XL, XU = np.column_stack([X[L], f[L]]), np.column_stack([X[U], f[U]])
    S = sort_and_stats(fL, YL, fU, K, np.zeros(1), True, True, rng)
    res = {}
    for arm, (ctrl, lam) in {"classical": ("none", "tuned"), "ppipp": ("lin", "tuned"), "calppi": ("both", "tuned")}.items():
        e, s = combine(*S, n, N, ctrl, lam); res[arm] = (e[0], s[0])
    # X-augmented cross-fitted control
    fold = rng.permutation(n) % K; a = np.empty(n); abar = np.zeros(N)
    for k in range(K):
        m = HistGradientBoostingRegressor(max_iter=100, learning_rate=0.1, max_leaf_nodes=8, min_samples_leaf=20, random_state=0).fit(XL[fold != k], YL[fold != k])
        a[fold == k] = m.predict(XL[fold == k]); abar += m.predict(XU) / K
    C = np.column_stack([a, fL]); Cu = np.column_stack([abar, fU])
    ML = np.zeros((1, 3)); SL = np.zeros((1, 3, 3)); MU = np.zeros((1, 2)); SU = np.zeros((1, 2, 2))
    A = np.column_stack([YL, a, fL]); ML[0] = A.mean(0); SL[0] = np.cov(A.T); MU[0] = Cu.mean(0); SU[0] = np.cov(Cu.T)
    e, s = combine(ML, SL, MU, SU, n, N, "both", "tuned"); res["calppi_X"] = (e[0], s[0])
    for arm, (e, s) in res.items():
        rows.append(dict(rep=r, arm=arm, est=e, se=s, truth=truth))
df = pd.DataFrame(rows); df["cover"] = (np.abs(df.est - df.truth) <= C95 * df.se); df["width"] = 2 * C95 * df.se
g = df.groupby("arm").agg(cover=("cover", "mean"), width=("width", "mean"), width_se=("width", lambda x: x.std() / np.sqrt(len(x))))
g["ratio_vs_ppipp"] = g.width / g.loc["ppipp", "width"]; g["n"] = n; g["N"] = N; g["dataset"] = name; g["reps"] = reps
g.to_csv(os.path.join(RESULTS, f"e9_{name}_n{n}_N{N}.csv")); print(g.round(4))

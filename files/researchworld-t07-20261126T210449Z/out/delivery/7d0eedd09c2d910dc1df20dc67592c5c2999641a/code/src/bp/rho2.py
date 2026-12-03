"""Item-level predictability (rho^2) of test models from source features, and the source-only
pseudo-extrapolation diagnostic.

For test model y (0/1 over N items) and a source-built item predictor g, rho^2 = R^2 of the best
(in-sample OLS, p<=5 parameters) linear calibration of y on g's features; for the full-vector ridge
predictor it is the 5-fold item-cross-validated R^2 (best of 4 ridge strengths: ceiling-type number).
Diagnostic (sources only): the strongest 10% of the sources play the test models, predictors are built
from the remaining sources; `pseudo_top` is the mean rho^2 over them, `pseudo_rand` the same with a random
10% of sources (the contrast that isolates "stronger than the rest").

usage: python -m bp.rho2 BENCH OUT.parquet [--regimes ...]
"""
import argparse
import numpy as np
import pandas as pd
from . import data


def feats(S, front=0.2):
    s = S.mean(0)
    acc = S.mean(1)
    top = np.argsort(acc)[-max(3, int(round(front * S.shape[0]))):]
    sf = S[top].mean(0)
    Sc = S - S.mean(0)
    _, sv, Vt = np.linalg.svd(Sc, full_matrices=False)
    pca = (Vt[:5].T * sv[:5])
    return {"s": s[:, None], "sf": np.stack([s, sf], 1), "pca5": pca}


def ols_r2(F, Y):
    """R^2 of OLS (with intercept) of each row of Y (t,N) on F (N,p)."""
    X = np.concatenate([np.ones((F.shape[0], 1)), F], 1).astype(np.float64)
    beta, *_ = np.linalg.lstsq(X, Y.T.astype(np.float64), rcond=None)
    res = Y.T - X @ beta
    tot = ((Y.T - Y.T.mean(0)) ** 2).sum(0)
    return 1 - (res ** 2).sum(0) / np.maximum(tot, 1e-12)


def ridge_cv_r2(S, Y, lams=(1.0, 10.0, 100.0, 1000.0), K=5, seed=0):
    """5-fold item-CV R^2 of ridge regression of y (per test model) on the items' source vectors."""
    X = S.T.astype(np.float64)  # (N,m)
    N, m = X.shape
    X = X - X.mean(0)
    rng = np.random.default_rng(seed)
    fold = rng.permutation(N) % K
    best = np.full(Y.shape[0], -np.inf)
    ss_tot = ((Y - Y.mean(1, keepdims=True)) ** 2).sum(1)
    for lam in lams:
        sse = np.zeros(Y.shape[0])
        for k in range(K):
            tr, va = fold != k, fold == k
            mu = X[tr].mean(0)
            Xt = X[tr] - mu
            ym = Y[:, tr].mean(1, keepdims=True)
            W = np.linalg.solve(Xt.T @ Xt + lam * np.eye(m), Xt.T @ (Y[:, tr] - ym).T)  # (m,t)
            pred = (X[va] - mu) @ W + ym.T
            sse += ((Y[:, va].T - pred) ** 2).sum(0)
        best = np.maximum(best, 1 - sse / np.maximum(ss_tot, 1e-12))
    return best


def table_for(S, Yt, seed):
    F = feats(S)
    out = {f"rho2_{k}": ols_r2(v, Yt) for k, v in F.items()}
    out["rho2_ridge_cv"] = ridge_cv_r2(S, Yt, seed=seed)
    return out


def pseudo(S, seed):
    """Strongest 10% of sources as pseudo-test vs random 10% (control); predictors from the rest."""
    m = S.shape[0]
    acc = S.mean(1)
    k = max(3, m // 10)
    top = np.argsort(acc)[-k:]
    rnd = np.random.default_rng(seed).choice(m, k, replace=False)
    res = {}
    for name, te in (("top", top), ("rand", rnd)):
        src = np.setdiff1d(np.arange(m), te)
        t = table_for(S[src], S[te], seed)
        for key, v in t.items():
            res[f"pseudo_{name}_{key[5:]}"] = float(np.mean(v))
        res[f"pseudo_{name}_acc"] = float(acc[te].mean())
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("bench"); ap.add_argument("out")
    ap.add_argument("--regimes", default="r1_10,r0,r2,r1_5,r1_20,thin_top,thin_rand,r3")
    a = ap.parse_args()
    Y, names, fam = data.load(a.bench)
    rows, seen = [], set()
    for reg in a.regimes.split(","):
        for fname, src, te in data.folds(Y, fam, reg):
            key = frozenset(te.tolist())
            if key in seen:
                continue
            seen.add(key)
            S, Yt = Y[src], Y[te]
            t = table_for(S, Yt, 0)
            ps = pseudo(S, 0)
            accS = S.mean(1)
            df = pd.DataFrame(t)
            df["bench"], df["fold"], df["model"] = a.bench, fname, te
            df["truth"] = Yt.mean(1)
            df["src_max_acc"] = accS.max()
            df["family"] = fam[te]
            for k, v in ps.items():
                df[k] = v
            rows.append(df)
            print(a.bench, fname, flush=True)
    pd.concat(rows).to_parquet(a.out)

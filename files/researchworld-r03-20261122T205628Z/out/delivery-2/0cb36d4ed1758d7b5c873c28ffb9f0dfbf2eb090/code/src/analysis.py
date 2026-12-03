"""Aggregation, bootstrap CIs over held-out models, paired differences with Holm correction."""
import glob, json
import numpy as np, pandas as pd

KEYS = ['model', 'k', 'selector', 'method']


def load(setting_dir):
    fs = sorted(glob.glob(f"{setting_dir}/rec_rep*.parquet"))
    df = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    return df


def per_model(df):
    """mean over repetitions (cross-fits) per held-out model: the unit of replication."""
    num = [c for c in df.columns if c not in KEYS + ['rep', 'fold']]
    return df.groupby(KEYS)[num].mean().reset_index()


def boot_idx(n, B=4000, seed=0):
    rng = np.random.default_rng(seed)
    return rng.integers(0, n, (B, n))


def pivot(pm, selector, method, metric='mse'):
    """models x k matrix for one (selector, method)."""
    d = pm[(pm.selector == selector) & (pm.method == method)]
    return d.pivot(index='model', columns='k', values=metric)


def curve(pm, selector, method, metric='mse', rmse=True, B=4000, seed=0):
    P = pivot(pm, selector, method, metric)
    P = P.dropna()
    idx = boot_idx(len(P), B, seed)
    V = P.values
    boots = V[idx].mean(1)                     # (B, nk)
    est = V.mean(0)
    f = np.sqrt if rmse else (lambda x: x)
    lo, hi = np.percentile(boots, [2.5, 97.5], axis=0)
    return pd.DataFrame(dict(k=P.columns, est=f(est), lo=f(lo), hi=f(hi), n_models=len(P)))


def paired(pm, a, b, metric='mse', ks=None, B=10000, seed=0):
    """a, b = (selector, method). difference a - b (negative: a better for an error metric), per k; rel = diff / mean of b."""
    A = pivot(pm, *a, metric=metric); Bm = pivot(pm, *b, metric=metric)
    common = A.index.intersection(Bm.index); ks = ks or sorted(set(A.columns) & set(Bm.columns))
    D = (A.loc[common, ks] - Bm.loc[common, ks]).dropna()
    idx = boot_idx(len(D), B, seed); V = D.values
    boots = V[idx].mean(1); est = V.mean(0)
    lo, hi = np.percentile(boots, [2.5, 97.5], axis=0)
    p = 2 * np.minimum((boots <= 0).mean(0), (boots >= 0).mean(0)).clip(min=1.0 / B)
    return pd.DataFrame(dict(k=ks, diff=est, lo=lo, hi=hi, p=p, n_models=len(D),
                             rel=est / Bm.loc[common, ks].mean(0).values))


def holm(p):
    p = np.asarray(p); order = np.argsort(p); m = len(p)
    adj = np.empty(m); run = 0.0
    for r, i in enumerate(order):
        run = max(run, (m - r) * p[i]); adj[i] = min(run, 1.0)
    return adj


def f1_top10(pm, selector, method):
    d = pm[(pm.selector == selector) & (pm.method == method)].groupby('k')[['t10_tp', 't10_fp', 't10_fn']].sum()
    return (2 * d.t10_tp / (2 * d.t10_tp + d.t10_fp + d.t10_fn)).rename('f1_top10')

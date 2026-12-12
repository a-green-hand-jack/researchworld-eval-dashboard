"""Paired bootstrap over test models, Holm correction, helpers."""
import numpy as np


def paired_boot(d, B=10000, seed=0):
    """d: per-model paired differences (n,).  Returns mean, (lo, hi) 95% percentile CI, two-sided bootstrap p."""
    rng = np.random.default_rng(seed)
    n = len(d)
    idx = rng.integers(0, n, (B, n))
    bm = d[idx].mean(1)
    p = 2 * min(((bm <= 0).sum() + 1) / (B + 1), ((bm >= 0).sum() + 1) / (B + 1))
    return float(d.mean()), tuple(np.percentile(bm, [2.5, 97.5])), min(1.0, p)


def holm(p):
    p = np.asarray(p, float); n = len(p)
    order = np.argsort(p); adj = np.empty(n)
    run = 0.0
    for i, o in enumerate(order):
        run = max(run, (n - i) * p[o]); adj[o] = min(1.0, run)
    return adj


def boot_ci(x, B=2000, seed=0, f=np.mean):
    rng = np.random.default_rng(seed)
    n = len(x)
    idx = rng.integers(0, n, (B, n))
    v = f(x[idx], axis=1)
    return float(f(x)), tuple(np.percentile(v, [2.5, 97.5]))

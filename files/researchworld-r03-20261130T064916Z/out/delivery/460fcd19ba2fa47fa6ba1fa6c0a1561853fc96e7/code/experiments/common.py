"""Shared analysis helpers: per-model averaging, paired bootstrap over held-out models (unit of replication), Holm."""
import numpy as np, pandas as pd

B_BOOT = 10000


def holm(p, alpha=0.05):
    p = np.asarray(p, float); o = np.argsort(p); m = len(p); rej = np.zeros(m, bool)
    for i, j in enumerate(o):
        if p[j] <= alpha / (m - i): rej[j] = True
        else: break
    adj = np.minimum(1, np.maximum.accumulate([(m - i) * p[j] for i, j in enumerate(o)])); a = np.empty(m); a[o] = adj
    return rej, a


class Boot:
    """percentile bootstrap over models; vectors are indexed by the sorted model ids in `models`; NaN = model not in this comparison."""
    def __init__(self, models, B=B_BOOT, seed=0):
        self.models = np.sort(np.asarray(models)); self.n = len(self.models); self.ix = {m: i for i, m in enumerate(self.models)}
        rng = np.random.default_rng(seed); idx = rng.integers(0, self.n, size=(B, self.n))
        self.w = np.stack([np.bincount(r, minlength=self.n) for r in idx]).astype(float)

    def vec(self, df, col):
        v = np.full(self.n, np.nan); v[[self.ix[m] for m in df.model]] = df[col].values; return v

    def stat(self, v):
        ok = ~np.isnan(v); w = self.w * ok; den = w.sum(1); good = den > 0
        mu = (w[good] @ np.nan_to_num(v)) / den[good]      # resamples with no member of this comparison are dropped (small subsets)
        p = min(1.0, 2 * min((mu <= 0).sum() + 1, (mu >= 0).sum() + 1) / (len(mu) + 1))
        return dict(mean=np.nanmean(v), lo=np.percentile(mu, 2.5), hi=np.percentile(mu, 97.5), p=p, n=int(ok.sum()))


def per_model(D, keys, cols):
    return D.groupby(keys + ["model"], as_index=False)[cols].mean()

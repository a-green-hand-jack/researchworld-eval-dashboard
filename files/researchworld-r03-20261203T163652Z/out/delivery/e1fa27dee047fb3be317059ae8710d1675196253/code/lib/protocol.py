"""Held-out-model evaluation protocol: fold construction, per-fold context, selector/predictor grid, metrics."""
import numpy as np, pandas as pd
from scipy.stats import rankdata
from . import fa as FA, selectors as SEL, predictors as PR

KS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 48, 64]
RANKS = [1, 2, 3, 4, 6, 8]


class Ctx:
    """Everything fitted from the training rows of one fold (never sees the test rows)."""

    def __init__(self, Xtr, cats, ks, rng, ranks=RANKS, inner=4, n_iter=150):
        self.N = Xtr.shape[1]
        self.mu = np.nanmean(Xtr, 0); self.sd = np.nanstd(Xtr, 0) + 1e-9
        self.Z = (Xtr - self.mu) / self.sd
        self.mask = ~np.isnan(self.Z)
        self.cats = cats
        self.ks = ks
        self.ranks = [r for r in ranks if r <= max(1, self.N // 2)]
        self._fa = {r: FA.fa_em(self.Z, r, n_iter=n_iter) for r in self.ranks}
        self.rank_k = self._choose_ranks(inner, rng, n_iter)
        self.rsel = self.rank_k[ks[min(len(ks) - 1, 4)]] if ks else self.ranks[0]
        self.Zhat = FA.complete(self._fa[self.rsel], self.Z)
        C = np.corrcoef(self.Zhat.T)
        self.C = np.nan_to_num(C)

    def fa_for(self, r=None):
        return self._fa[self.rsel if r is None else r]

    def _choose_ranks(self, inner, rng, n_iter):
        n = self.Z.shape[0]
        folds = np.array_split(rng.permutation(n), min(inner, n))
        err = {(r, k): [] for r in self.ranks for k in self.ks}
        for f in folds:
            tr = np.setdiff1d(np.arange(n), f)
            fits = {r: FA.fa_em(self.Z[tr], r, n_iter=n_iter) for r in self.ranks}
            for i in f:
                obs = np.flatnonzero(self.mask[i])
                for k in self.ks:
                    if len(obs) <= k + 1:
                        continue
                    for _ in range(3):
                        S = rng.choice(obs, size=k, replace=False)
                        T = np.setdiff1d(obs, S)
                        for r in self.ranks:
                            P = FA.predict(fits[r], S, self.Z[i:i + 1, S])[0]
                            err[(r, k)].append(np.mean((P[T] - self.Z[i, T]) ** 2))
        out = {}
        for k in self.ks:
            m = {r: np.mean(err[(r, k)]) if err[(r, k)] else np.inf for r in self.ranks}
            best = min(m.values())
            out[k] = min(r for r in self.ranks if m[r] <= 1.02 * best)  # smallest rank within 2% of the best
        return out


def make_folds(models, groups, complete, n_folds, rng):
    """Assign whole groups (families) to folds; returns list of (train_idx, test_idx), test = complete rows in the fold."""
    ug = np.array(sorted(set(groups)))
    ug = ug[rng.permutation(len(ug))]
    sizes = {g: sum(1 for x in groups if x == g) for g in ug}
    load = np.zeros(n_folds); assign = {}
    for g in sorted(ug, key=lambda g: -sizes[g]):
        f = int(np.argmin(load)); assign[g] = f; load[f] += sizes[g]
    fold_of = np.array([assign[g] for g in groups])
    out = []
    for f in range(n_folds):
        te = np.flatnonzero((fold_of == f) & complete)
        tr = np.flatnonzero(fold_of != f)
        if len(te):
            out.append((tr, te))
    return out


def metrics(P, Zte, S, sd, target_mask=None):
    """Per-model metrics on the targets = non-selected benchmarks (within target_mask when given). P, Zte: n x N (z scale)."""
    T = np.setdiff1d(np.arange(P.shape[1]) if target_mask is None else np.flatnonzero(target_mask), S)
    e = (P - Zte)[:, T]
    raw = e * sd[T]
    return (np.sqrt((e ** 2).mean(1)), np.sqrt((raw ** 2).mean(1)), np.abs(raw.mean(1)))

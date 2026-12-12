"""Source-only plans and target-only predictors for binary benchmark panels."""
from __future__ import annotations

import numpy as np
from scipy.linalg import solve
from scipy.special import expit, logit
from sklearn.cluster import MiniBatchKMeans

LAMBDA = .03
STRATA = 4


class Archive:
    def __init__(self, source: np.ndarray):
        self.x = np.ascontiguousarray(source, dtype=np.float64)
        self.mu = self.x.mean(axis=0)
        self.z = (self.x - self.mu) / np.sqrt(len(self.x))
        self.avg = self.z.mean(axis=1)
        self.norms = np.einsum('ij,ij->j', self.z, self.z)
        # Difficulty ties broken by immutable archive column index.
        self.order = np.argsort(self.mu, kind='stable')

    def greedy(self, k: int) -> np.ndarray:
        """Nested forward ridge selection via Schur complements."""
        z = self.z
        d = self.norms + LAMBDA
        g = z.T @ self.avg
        L = np.zeros((z.shape[1], k))
        sel = np.empty(k, dtype=int)
        used = np.zeros(len(g), dtype=bool)
        for t in range(k):
            merit = np.where(used, -np.inf, g*g / d)
            s = sel[t] = np.argmax(merit)
            used[s] = True
            v = (z.T @ z[:, s] - np.einsum('ij,j->i', L[:, :t], L[s, :t])) / np.sqrt(d[s])
            L[:, t] = v
            g -= v * (g[s] / np.sqrt(d[s]))
            d -= v*v
            assert np.min(d[~used]) >= LAMBDA - 1e-10
            d[used] = LAMBDA  # selected entries are never examined again
        return sel

    def weights(self, idx: np.ndarray, rhs: np.ndarray) -> np.ndarray:
        z = self.z[:, idx]
        K = z.T @ z
        K.flat[::len(idx)+1] += LAMBDA
        return solve(K, z.T @ rhs, assume_a='pos')

    def direct(self, idx: np.ndarray, observed: np.ndarray) -> np.ndarray:
        # Equivalent to ridge of full benchmark means on the panel, with intercept.
        return self.mu.mean() + (observed - self.mu[idx]) @ self.weights(idx, self.avg)

    def aux(self, idx: np.ndarray, observed: np.ndarray, rest: np.ndarray) -> np.ndarray:
        # Multiresponse ridge shares the same inverse across all unobserved items.
        return np.clip(self.mu[rest] + (observed - self.mu[idx]) @ self.weights(idx, self.z[:, rest]), 0, 1)

    def aipw(self, idx: np.ndarray, observed: np.ndarray) -> np.ndarray:
        # Eq. 3 of Zhang et al. with ridge(alpha=10, fit_intercept=True):
        # mean(y_S) + (x_bar_U - x_bar_S) beta. Here U denotes ALL items.
        # Dual solver for p >> k; common regression design across target rows.
        xs = self.x[:, idx].T
        xm = xs.mean(axis=0)
        q = xs - xm
        K = q @ q.T
        K.flat[::len(idx)+1] += 10.
        return observed.mean(axis=1) + observed @ solve(K, q @ (self.x.mean(axis=1) - xm), assume_a='pos')

    def anchor(self, k: int, seed: int):
        """Response-vector clustering (mini-batch version of centroid anchors)."""
        cols = np.ascontiguousarray(self.x.T, dtype=np.float32)
        km = MiniBatchKMeans(n_clusters=k, batch_size=1024, max_iter=50,
                             n_init=3, random_state=seed, reassignment_ratio=0).fit(cols)
        idx = np.full(k, -1, dtype=int)
        sizes = np.bincount(km.labels_, minlength=k)
        for c in np.flatnonzero(sizes):
            loc = np.flatnonzero(km.labels_ == c)
            idx[c] = loc[np.argmin(np.square(cols[loc] - km.cluster_centers_[c]).sum(axis=1))]
        # Empty clusters have zero weight. Give them a distinct near-centroid query.
        free = np.ones(len(cols), dtype=bool)
        free[idx[idx >= 0]] = False
        for c in np.flatnonzero(sizes == 0):
            ds = np.square(cols - km.cluster_centers_[c]).sum(axis=1)
            idx[c] = np.argmin(np.where(free, ds, np.inf))
            free[idx[c]] = False
        return idx, sizes / len(cols)

    def score_irt(self):
        """Score-proxy 2PL: source abilities fixed to standardized full scores."""
        theta = self.x.mean(axis=1)
        theta = (theta - theta.mean()) / max(theta.std(), 1e-8)
        t = theta[:, None]
        a = np.ones(self.x.shape[1]); b = logit((self.mu * len(t) + .5) / (len(t) + 1))
        for _ in range(24):
            p = expit(t * a + b)
            b += np.clip(((self.x - p).sum(axis=0) - b) / ((p * (1-p)).sum(axis=0) + 1), -1, 1)
            p = expit(t * a + b)
            a = np.maximum(0, a + np.clip(((t * (self.x - p)).sum(axis=0) - a) /
                                         ((t*t*p*(1-p)).sum(axis=0) + 1), -1, 1))
        return a, b


def irt_predict(a, b, idx, observed):
    # One-dimensional convex MAP; bracket all roots and bisect.
    aa, bb = a[idx], b[idx]
    bound = 4 * aa.sum() + 1
    lo = np.full(len(observed), -bound); hi = -lo
    for _ in range(38):
        mid = (lo+hi)/2
        grad = (observed - expit(mid[:, None]*aa + bb)) @ aa - mid/4
        lo, hi = np.where(grad >= 0, mid, lo), np.where(grad >= 0, hi, mid)
    p = expit(((lo+hi)/2)[:, None]*a + b)
    p[:, idx] = observed
    return p.mean(axis=1)


def make_strata(order, core, n_audit):
    """Index lists; largest remainder proportional allocation with >=2 draws."""
    tail = order[~np.isin(order, core)]
    parts = list(np.array_split(tail, STRATA))
    sizes = np.array([len(p) for p in parts])
    quota = n_audit * sizes / sizes.sum()
    ns = np.floor(quota).astype(int)
    ns[np.argsort(ns-quota, kind='stable')[:n_audit-ns.sum()]] += 1
    assert np.all((ns >= 2) & (ns <= sizes)) and ns.sum() == n_audit
    return parts, sizes, ns


def audit_panels(order, core, n_audit, reps, rng):
    parts, sizes, ns = make_strata(order, core, n_audit)
    # Permute indices relative to concatenated strata so scoring cannot use
    # unqueried outcomes; mapping to original column IDs is done by caller.
    offsets = np.r_[0, np.cumsum(sizes)]
    pos = np.column_stack([np.stack([rng.choice(s, n, replace=False) for _ in range(reps)]) + off
                           for s, n, off in zip(sizes, ns, offsets)])
    return np.concatenate(parts), sizes, ns, pos


def audit_predict(y_core, y_audit, pred_tail, audit_pos, sizes, ns):
    """y_audit has shape (target, draw, sum(ns)); other rows are inaccessible."""
    N = y_core.shape[1] + sizes.sum()
    w = np.repeat(sizes/ns, ns)
    exact = y_core.sum(axis=1)[:, None]
    survey = (exact + y_audit @ w) / N
    if pred_tail is None:
        return survey, survey
    corrected = (exact + pred_tail.sum(axis=1)[:, None] + (y_audit-pred_tail[:, audit_pos]) @ w) / N
    return corrected, survey


def design_variance(residual, sizes, ns, N):
    """Scoring-only oracle variance of fixed-tail stratified residual mean."""
    parts = np.split(residual, np.cumsum(sizes)[:-1], axis=1)
    return sum((s/N)**2 * (1-n/s)/n * p.var(axis=1, ddof=1)
               for s, n, p in zip(sizes, ns, parts))

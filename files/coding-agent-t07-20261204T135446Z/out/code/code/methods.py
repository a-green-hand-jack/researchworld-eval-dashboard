"""Source-only panel design and estimators. Matrices are models x items."""
import numpy as np
from scipy.special import expit, logit, softmax
from sklearn.cluster import KMeans
from sklearn.utils.extmath import randomized_svd


def local_pairs(counts, neighbors=4):
    order = np.argsort(counts, kind='stable')
    a, b = [], []
    for j, i in enumerate(order):
        tail = order[j+1:]
        tail = tail[counts[tail] > counts[i]][:neighbors]
        a.extend([i] * len(tail))
        b.extend(tail)
    return np.asarray(a, dtype=int), np.asarray(b, dtype=int)


def embedding(source, seed, mix):
    mu = source.mean(0)
    score = (source - mu).T.copy()
    score -= score.mean(0)
    a, b = local_pairs(source.sum(1))
    if mix and len(a):
        gap = (source[a] - source[b]).T.copy()
        gap -= gap.mean(0)
        score = np.column_stack((score * (np.sqrt(1-mix) / max(np.linalg.norm(score), 1e-12)),
                                 gap * (np.sqrt(mix) / max(np.linalg.norm(gap), 1e-12))))
    u, s, _ = randomized_svd(score, n_components=min(12, *score.shape), n_iter=4, random_state=seed)
    return u * s


def balanced_blocks(emb, budget):
    """Recursively split blocks with capacities differing by at most one item."""
    n = len(emb)
    assert 1 <= budget <= n
    capacities = np.full(budget, n // budget, dtype=int)
    capacities[:n % budget] += 1
    cuts = np.r_[0, np.cumsum(capacities)]

    def rec(ix, lo, hi):
        if hi - lo == 1:
            return [ix]
        mid = (lo + hi) // 2
        coord = emb[ix].var(0).argmax()
        order = ix[np.argsort(emb[ix, coord], kind='stable')]
        split = cuts[mid] - cuts[lo]
        return rec(order[:split], lo, mid) + rec(order[split:], mid, hi)

    return rec(np.arange(n), 0, budget)


def cluster_anchors(emb, budget, seed):
    """Representative closest to centroid within each disjoint cluster."""
    fit = KMeans(n_clusters=budget, n_init=2, max_iter=60, random_state=seed).fit(emb)
    lab = fit.labels_
    sizes = np.bincount(lab, minlength=budget)
    dist = ((emb - fit.cluster_centers_[lab]) ** 2).sum(1)
    panels = [int(g[np.argmin(dist[g])]) for h in np.flatnonzero(sizes) if len(g := np.flatnonzero(lab == h))]
    # If fewer than budget distinct points, retain represented mass and query
    # arbitrary unused items with zero anchor weight.
    panels += np.setdiff1d(np.arange(len(emb)), panels)[:budget-len(panels)].tolist()
    weights = np.r_[sizes[sizes > 0] / len(emb), np.zeros(budget - np.count_nonzero(sizes))]
    return np.asarray(panels), weights


def block_weights(blocks):
    sizes = np.array([len(b) for b in blocks])
    return sizes / sizes.sum()


def block_panel(blocks, uniforms):
    return np.array([b[int(u * len(b))] for b, u in zip(blocks, uniforms)])


def difference(observed, items, weights, mu):
    return mu.mean() + (observed - mu[items]) @ weights


def ridge(source, obs, target):
    """Source-only exact leave-one-source-out MSE selection on centered ridge."""
    xm, ym = source.mean(0), target.mean()
    u, d, vh = np.linalg.svd(source - xm, full_matrices=False)
    cy = u.T @ (target - ym)
    d2 = d ** 2
    alphas = np.array([0.1, 1., 10., 100., 1000.])
    filt = d2[:, None] / (d2[:, None] + alphas)
    residual = target[:, None] - ym - u @ (cy[:, None] * filt)
    denom = 1 - 1 / len(source) - u**2 @ filt
    choice = np.mean((residual / denom)**2, axis=0).argmin()
    beta = vh.T @ (cy * d / (d2 + alphas[choice]))
    return np.clip(ym + (obs - xm) @ beta, 0., 1.)


def aipw(source_panel, obs, all_source_mean, n):
    """Pinned Zhang et al. implementation, algebraically reduced (Ridge alpha=10).

    The intercept makes the training residual mean zero. The packaged
    estimator then returns the mean ridge prediction on the complement.
    """
    x = source_panel.astype(np.float64).T
    k = len(x)
    mean = x.mean(0)
    x -= mean
    shift = (all_source_mean - mean) * n / (n - k)
    u = np.linalg.solve(x @ x.T + 10*np.eye(k), x @ shift)
    return obs.mean(1) + obs @ u


class ItemCurves:
    """Logistic item curves calibrated on standardized source logit accuracy.

    A finite grid with a broad Gaussian prior integrates unknown target ability.
    This is a computationally lightweight 2PL-like baseline/nuisance, not a
    reproduction of variational multidimensional IRT.
    """
    def __init__(self, source):
        m, n = source.shape
        t = logit((source.sum(1) + .5) / (n + 1))
        t = ((t - t.mean()) / max(t.std(), 1e-6))[:, None]
        b = logit((source.sum(0) + .5) / (m + 1)).astype(np.float64)
        a = np.zeros_like(b)
        penalty = .01 * m
        for _ in range(18):
            p = expit(a * t + b)
            err = source - p
            w = p * (1-p)
            hb = w.sum(0) + penalty
            ha = (w * t**2).sum(0) + penalty
            hab = (w * t).sum(0)
            gb = err.sum(0) - penalty * b
            ga = (err * t).sum(0) - penalty * a
            det = hb * ha - hab**2
            b += np.clip((ha * gb - hab * ga) / det, -1., 1.)
            a += np.clip((hb * ga - hab * gb) / det, -1., 1.)
        self.params = np.column_stack((a, b))
        grid = np.linspace(-5., 5., 81)
        self.prior = -.5 * (grid / 2.)**2
        self.logits = b + grid[:, None] * a
        self.prob = expit(self.logits)
        self.log_zero = -np.logaddexp(0, self.logits)

    def posterior(self, obs, idx):
        return softmax(self.prior + obs @ self.logits[:, idx].T + self.log_zero[:, idx].sum(1), axis=1)

    def pirt(self, obs, idx):
        post = self.posterior(obs, idx)
        return (obs.sum(1) + post @ (self.prob.sum(1) - self.prob[:, idx].sum(1))) / self.prob.shape[1]

    def srs_crossfit(self, obs, idx):
        """Symmetrized cross-fit difference for a uniform ordered sample."""
        n = self.prob.shape[1]
        total = self.prob.sum(1)
        fit = np.arange(len(idx)) % 2 == 0
        est = 0.
        for sel in (fit, ~fit):
            ia, ib = idx[sel], idx[~sel]
            ya, yb = obs[:, sel], obs[:, ~sel]
            post = self.posterior(ya, ia)
            est += ya.sum(1) + (n-len(ia))*yb.mean(1) + post @ (
                total - self.prob[:, ia].sum(1) - (n-len(ia))*self.prob[:, ib].mean(1))
        return est / (2*n)

    def prepare_crossfit(self, blocks, fold):
        return [self.prob[:, np.concatenate([b for b, f in zip(blocks, fold) if f == j])].sum(1)
                / self.prob.shape[1] for j in (0, 1)]

    def crossfit(self, obs, idx, weights, fold, ref):
        estimate = obs @ weights
        for j in (0, 1):
            same = fold == j
            post = self.posterior(obs[:, ~same], idx[~same])
            estimate += post @ (ref[j] - self.prob[:, idx[same]] @ weights[same])
        return estimate


def srs_cov(data, budget):
    """Exact design covariance across targets given a common SRSWOR panel."""
    n = data.shape[1]
    d = data - data.mean(1, keepdims=True)
    return (d @ d.T) * ((1 - budget / n) / (budget * (n - 1)))


def block_cov(data, blocks):
    """Exact design covariance across targets given *fixed* item offsets."""
    n = data.shape[1]
    # Product over centered columns with each column scaled by sqrt(n_h)/N.
    z = np.empty_like(data)
    for b in blocks:
        x = data[:, b]
        z[:, b] = (x - x.mean(1, keepdims=True)) * (np.sqrt(len(b)) / n)
    return z @ z.T

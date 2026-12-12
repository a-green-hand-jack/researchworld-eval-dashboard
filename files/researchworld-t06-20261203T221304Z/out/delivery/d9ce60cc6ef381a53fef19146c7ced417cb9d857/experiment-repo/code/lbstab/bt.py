"""Bradley-Terry MLE with an optional covariate (position / home), influence and sandwich SEs.

Model: P(i beats j) = sigmoid(theta_i - theta_j + gamma * c).  Outcomes y in {0, .5, 1} (ties are half-wins,
fitted with the logistic quasi-likelihood, as Arena does).  beta = (theta_0..theta_{P-1}, gamma).
A small ridge (RIDGE) on theta fixes the shift invariance (and keeps non-separated fits unchanged to ~1e-6).
"""
from dataclasses import dataclass
import numpy as np

RIDGE = 1e-4


@dataclass
class Votes:
    i: np.ndarray          # int, first player (the one y refers to)
    j: np.ndarray          # int, second player
    y: np.ndarray          # float in {0, .5, 1}: outcome for i
    c: np.ndarray          # float covariate (+1 position A / home, -1 away, 0 neutral)
    P: int                 # number of players
    names: list
    cluster: np.ndarray = None   # int cluster id per vote (None -> every vote is its own cluster)
    use_cov: bool = True

    @property
    def N(self):
        return len(self.i)

    def subset(self, idx):
        idx = np.asarray(idx)
        return Votes(self.i[idx], self.j[idx], self.y[idx], self.c[idx], self.P, self.names,
                     None if self.cluster is None else self.cluster[idx], self.use_cov)


def _sig(z):
    return 0.5 * (1.0 + np.tanh(0.5 * z))


def _eta(V, beta, i=None, j=None, c=None):
    i = V.i if i is None else i
    j = V.j if j is None else j
    c = V.c if c is None else c
    e = beta[i] - beta[j]
    if V.use_cov:
        e = e + beta[V.P] * c
    return e


def grad_hess(V, beta, y, w, i=None, j=None, c=None):
    """Score s = sum w (y-p) x and information H = sum w p(1-p) x x^T + ridge, dimension P+1 (gamma last)."""
    i = V.i if i is None else i
    j = V.j if j is None else j
    c = V.c if c is None else c
    P = V.P
    p = _sig(_eta(V, beta, i, j, c))
    r = w * (y - p)
    d = w * p * (1 - p)
    g = np.zeros(P + 1)
    g[:P] = np.bincount(i, r, P) - np.bincount(j, r, P)
    H = np.zeros((P + 1, P + 1))
    Hp = (np.bincount(i * P + i, d, P * P) + np.bincount(j * P + j, d, P * P)
          - np.bincount(i * P + j, d, P * P) - np.bincount(j * P + i, d, P * P)).reshape(P, P)
    H[:P, :P] = Hp
    if V.use_cov:
        g[P] = np.sum(r * c)
        hg = np.bincount(i, d * c, P) - np.bincount(j, d * c, P)
        H[:P, P] = hg
        H[P, :P] = hg
        H[P, P] = np.sum(d * c * c) + 1e-8
    else:
        H[P, P] = 1.0
    H[np.arange(P), np.arange(P)] += RIDGE
    g[:P] -= RIDGE * beta[:P]
    return g, H


def loglik(V, beta, y, w):
    e = _eta(V, beta)
    ll = np.sum(w * (y * (-np.logaddexp(0, -e)) + (1 - y) * (-np.logaddexp(0, e))))
    return ll - 0.5 * RIDGE * np.sum(beta[:V.P] ** 2)


def fit(V, y=None, w=None, beta0=None, tol=1e-9, maxit=50):
    """Newton with step halving on the concave penalised log-likelihood. Returns beta."""
    y = V.y if y is None else y
    w = np.ones(V.N) if w is None else w
    beta = np.zeros(V.P + 1) if beta0 is None else beta0.copy()
    ll = loglik(V, beta, y, w)
    for _ in range(maxit):
        g, H = grad_hess(V, beta, y, w)
        step = np.linalg.solve(H, g)
        t = 1.0
        while t > 1e-6:
            nb = beta + t * step
            nl = loglik(V, nb, y, w)
            if nl >= ll - 1e-12:
                break
            t *= 0.5
        beta, ll = nb, nl
        if np.max(np.abs(t * step)) < tol:
            break
    return beta


def pair_vec(P, i, j):
    a = np.zeros(P + 1)
    a[i] = 1.0
    a[j] -= 1.0
    return a


def psi(V, beta, a, y=None, w=None, H=None):
    """Per-vote first-order effect of ADDING vote v on a^T beta:  psi_v = (y_v - p_v) a^T H^-1 x_v
    (removal of v changes a^T beta by -psi_v).  Returns psi, h (h_v = a^T H^-1 x_v), p."""
    y = V.y if y is None else y
    w = np.ones(V.N) if w is None else w
    if H is None:
        _, H = grad_hess(V, beta, y, w)
    u = np.linalg.solve(H, a)
    h = u[V.i] - u[V.j] + (u[V.P] * V.c if V.use_cov else 0.0)
    p = _sig(_eta(V, beta))
    return w * (y - p) * h, h, p, u


def sandwich_se(V, psi_v, cluster=True):
    """SE of a^T beta: sqrt(sum_clusters (sum_v psi_v)^2).  cluster=False -> vote unit."""
    if cluster and V.cluster is not None:
        s = np.bincount(V.cluster, psi_v)
        return float(np.sqrt(np.sum(s ** 2)))
    return float(np.sqrt(np.sum(psi_v ** 2)))


def bootstrap_betas(V, B, seed, cluster=False, beta0=None):
    """Nonparametric bootstrap refits (vote or cluster resampling). Returns (B, P+1)."""
    rng = np.random.default_rng(seed)
    out = np.empty((B, V.P + 1))
    if cluster and V.cluster is not None:
        ncl = V.cluster.max() + 1
        order = np.argsort(V.cluster, kind="stable")
        starts = np.searchsorted(V.cluster[order], np.arange(ncl + 1))
    for b in range(B):
        if cluster and V.cluster is not None:
            cl = rng.integers(0, ncl, ncl)
            cnt = np.bincount(cl, minlength=ncl)
            w = cnt[V.cluster].astype(float)
        else:
            w = np.bincount(rng.integers(0, V.N, V.N), minlength=V.N).astype(float)
        out[b] = fit(V, w=w, beta0=beta0)
    return out

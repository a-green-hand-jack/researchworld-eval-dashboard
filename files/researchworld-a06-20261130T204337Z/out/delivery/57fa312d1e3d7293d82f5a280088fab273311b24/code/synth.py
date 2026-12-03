"""Synthetic item x configuration outcome models with a known superpopulation truth.

Model: Y_ik ~ Bernoulli(sigmoid(a_k + b_k z_i + w eta_ik)); z_i from a sampler (default N(0,1)) is the
item difficulty shared by all configurations (this makes candidate outcomes correlated), eta_ik ~ N(0,1)
is a candidate-specific item effect.  theta_k = E[Y_ik] is computed by quadrature (or, when z has an
empirical sampler, by averaging over its support), so truth for any selected configuration is exact.
"""
import numpy as np
from scipy.special import expit

_GH_X, _GH_W = np.polynomial.hermite_e.hermegauss(40)
_GH_W = _GH_W / _GH_W.sum()


class Model:
    def __init__(self, a, b, w=0.0, z_support=None):
        """z_support: None for N(0,1), else 1-D array of difficulty values (empirical, equal weights)."""
        self.a, self.b, self.w = np.asarray(a, float), np.broadcast_to(np.asarray(b, float), np.shape(a)).copy(), float(w)
        self.z_support = None if z_support is None else np.asarray(z_support, float)
        self.K = len(self.a)

    def draw(self, N, rng):
        if self.z_support is None:
            z = rng.standard_normal(N)
        else:
            z = rng.choice(self.z_support, N) + 0.0
        eta = rng.standard_normal((N, self.K)) if self.w > 0 else 0.0
        p = expit(self.a[None] + z[:, None] * self.b[None] + self.w * eta)
        return (rng.random((N, self.K)) < p).astype(np.uint8)

    def theta(self):
        """Exact superpopulation accuracy of every configuration."""
        if self.z_support is None:
            zs, zw = _GH_X, _GH_W
        else:
            zs, zw = self.z_support, np.full(len(self.z_support), 1.0 / len(self.z_support))
        if self.w > 0:
            es, ew = _GH_X, _GH_W
            lin = self.a[None, None] + self.b[None, None] * zs[:, None, None] + self.w * es[None, :, None]
            return (expit(lin) * zw[:, None, None] * ew[None, :, None]).sum((0, 1))
        lin = self.a[None] + self.b[None] * zs[:, None]
        return (expit(lin) * zw[:, None]).sum(0)


def make_pool_model(K, mu_acc=0.35, sd_theta=0.02, b=1.0, w=0.0, rng=None, z_support=None):
    """Model with K configurations whose true accuracies are ~ N(mu_acc, sd_theta^2) (matched by
    adjusting the intercepts a_k with a root search on each theta_k)."""
    rng = rng or np.random.default_rng(0)
    target = np.clip(rng.normal(mu_acc, sd_theta, K), 0.02, 0.98)
    base = Model(np.zeros(K), b, w, z_support)
    a = np.zeros(K)
    for k in range(K):
        lo, hi = -8.0, 8.0
        for _ in range(50):
            mid = 0.5 * (lo + hi)
            m = Model(np.array([mid]), b, w, z_support)
            if m.theta()[0] < target[k]:
                lo = mid
            else:
                hi = mid
        a[k] = 0.5 * (lo + hi)
    return Model(a, b, w, z_support)


def fit_from_matrix(Y, shrink=0.0):
    """Fit sigmoid(a_k + b_k z_i) to a real 0/1 matrix, z_i = standardised logit of the item's mean
    accuracy over the *other* configurations of... (all configurations; the circularity is stated in
    the paper).  Returns Model with the empirical, jittered z support."""
    from sklearn.linear_model import LogisticRegression
    P, K = Y.shape
    m = np.clip(Y.mean(1), 0.5 / K, 1 - 0.5 / K)
    z = np.log(m / (1 - m))
    z = (z - z.mean()) / z.std()
    a = np.zeros(K); b = np.zeros(K)
    for k in range(K):
        lr = LogisticRegression(C=1e3, max_iter=500).fit(z[:, None], Y[:, k])
        a[k], b[k] = lr.intercept_[0], lr.coef_[0, 0]
    rng = np.random.default_rng(0)
    support = np.concatenate([z + rng.normal(0, 0.15, P) for _ in range(20)])
    return Model(a, b, 0.0, support)

"""Power-lambda geometry of the simplex.

Tsagris-Preston-Wood power (alpha) transformation, with the closure u_lam(p) = p^lam / sum_j p_j^lam:
z_lam(p) = H u_lam(p) / lam   (lam > 0),   z_0(p) = H log(p) / K,
H the (K-1) x K Helmert sub-matrix (the original is H (K u - 1)/lam; dividing by K makes every z_lam have the
Euclidean metric at the barycentre p = 1/K, and H 1 = 0 removes the constant). lam=1: affine image of the simplex
(Euclidean), lam -> 0: Aitchison (centred log-ratio).
"""
import numpy as np

_H = {}


def helmert(K):
    if K not in _H:
        H = np.zeros((K - 1, K))
        for i in range(1, K):
            H[i - 1, :i] = 1.0
            H[i - 1, i] = -i
            H[i - 1] /= np.sqrt(i * (i + 1))
        _H[K] = H
    return _H[K]


def zmap(P, lam, floor=1e-3):
    """Coordinates of compositions P (..., K) in the lam geometry -> (..., K-1).

    For lam = 0 values below `floor` are raised to `floor` and renormalised (zero rule)."""
    P = np.asarray(P, float)
    K = P.shape[-1]
    if lam == 0:
        Q = np.maximum(P, floor)
        Q = Q / Q.sum(-1, keepdims=True)
        u = np.log(Q) / K
    else:
        q = P ** lam
        u = q / q.sum(-1, keepdims=True) / lam
    return u @ helmert(K).T


def hell_dist(P, Q):
    """Great-circle distance between sqrt(P) and sqrt(Q) on the unit sphere."""
    c = np.sqrt(np.asarray(P) * np.asarray(Q)).sum(-1)
    return np.arccos(np.clip(c, -1.0, 1.0))


def log_measure(P, lam):
    """log |det d z_lam / d(p_1..p_{K-1})|: log density of the measure m_lam
    (Lebesgue measure in z_lam coordinates) w.r.t. Lebesgue dp_1..dp_{K-1}."""
    P = np.maximum(np.asarray(P, float), 1e-300)
    K = P.shape[-1]
    H = helmert(K)
    E = np.vstack([np.eye(K - 1), -np.ones((1, K - 1))])
    if lam == 0:
        J = np.einsum("ij,...jk->...ik", H, (1.0 / (K * P))[..., :, None] * E)
    else:
        q = P ** lam
        S = q.sum(-1, keepdims=True)
        u = q / S
        # dz/dp = (1/S) H (I - u 1^T) diag(p^(lam-1))
        A = H - np.einsum("ij,...j->...i", H, u)[..., :, None]  # H(I - u 1^T): rows i, cols j -> H_ij - (H u)_i
        J = np.einsum("...ij,...j,jk->...ik", A, P ** (lam - 1.0), E) / S[..., :, None]
    return np.linalg.slogdet(J)[1]


def ball_volume(r, dim):
    from scipy.special import gammaln
    return np.exp(0.5 * dim * np.log(np.pi) - gammaln(0.5 * dim + 1.0) + dim * np.log(r))

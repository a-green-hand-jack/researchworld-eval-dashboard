"""Bootstrap of votes (plain, or by cluster), done in class space."""
import numpy as np
import scipy.sparse as sp


def cluster_matrix(v):
    """Sparse (n_clusters, K*3) matrix of per-cluster class counts."""
    _, cl = np.unique(v.cluster, return_inverse=True)
    col = v.cls * 3 + v.y
    M = sp.csr_matrix((np.ones(v.n), (cl, col)), shape=(cl.max() + 1, v.K * 3))
    return M


def resample_counts(v, rng, cluster=True, M=None):
    """Counts (K,3) of one bootstrap replicate."""
    if cluster:
        M = M if M is not None else cluster_matrix(v)
        w = rng.multinomial(M.shape[0], np.full(M.shape[0], 1.0 / M.shape[0]))
        return np.asarray(M.T @ w).reshape(v.K, 3).astype(float)
    w = rng.multinomial(v.n, np.full(v.n, 1.0 / v.n))
    return v.counts(w)


def bootstrap_betas(v, P, B, seed, cluster=True, beta0=None):
    rng = np.random.default_rng(seed)
    M = cluster_matrix(v) if cluster else None
    beta0 = P.fit() if beta0 is None else beta0
    out = np.empty((B, P.D))
    for r in range(B):
        C = resample_counts(v, rng, cluster, M)
        if P.tie == "drop": C[:, 2] = 0
        out[r] = P.fit(C, beta0)
    return out


def delta_ci(betas, d, alpha=0.05):
    th = betas[:, :d]
    iu = np.triu_indices(d, 1)
    D = th[:, iu[0]] - th[:, iu[1]]
    return np.quantile(D, alpha / 2, axis=0), np.quantile(D, 1 - alpha / 2, axis=0)

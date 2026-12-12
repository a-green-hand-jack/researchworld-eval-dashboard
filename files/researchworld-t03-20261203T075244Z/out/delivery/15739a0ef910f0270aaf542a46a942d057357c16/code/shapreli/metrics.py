"""Reliability metrics for R repeated runs per instance.  phi_hat: (N,R,d); phi: (N,d) reference (exact)."""
import numpy as np

TIE_RTOL = 1e-6


def topk_mask(a, k):
    """boolean (...,d) mask of the k largest |a| along the last axis."""
    idx = np.argsort(-np.abs(a), axis=-1)[..., :k]
    m = np.zeros(a.shape, bool)
    np.put_along_axis(m, idx, True, axis=-1)
    return m


def valid_topk(phi, k):
    """Instance has a well-defined reference top-k set: k-th and (k+1)-th largest |phi| are not tied."""
    s = -np.sort(-np.abs(phi), axis=-1)
    if k >= phi.shape[-1]:
        return np.zeros(len(phi), bool)
    return (s[:, k - 1] - s[:, k]) > TIE_RTOL * np.maximum(s[:, 0], 1e-12)


def vs_reference(phi_hat, phi, ks=(1, 3)):
    """Per (instance, run) agreement with the reference."""
    out = {}
    nrm = np.linalg.norm(phi, axis=-1)[:, None]
    err = np.linalg.norm(phi_hat - phi[:, None, :], axis=-1)
    out["rel_l2"] = err / np.maximum(nrm, 1e-12)
    cos = (phi_hat * phi[:, None, :]).sum(-1) / np.maximum(np.linalg.norm(phi_hat, axis=-1) * nrm, 1e-12)
    out["cos"] = cos
    for k in ks:
        tr = topk_mask(phi, k)[:, None, :]
        te = topk_mask(phi_hat, k)
        inter = (tr & te).sum(-1)
        out[f"hit{k}"] = (inter == k).astype(float)
        out[f"jac{k}"] = inter / (2 * k - inter)
        # sign agreement among reference top-k features
        sg = np.sign(phi_hat) == np.sign(phi)[:, None, :]
        out[f"sign{k}"] = (sg & tr).sum(-1) / k
    return out


def _pairs_mean(G):
    """mean over off-diagonal pairs of (N,R,R) -> (N,)"""
    R = G.shape[1]
    return (G.sum((1, 2)) - np.trace(G, axis1=1, axis2=2)) / (R * (R - 1))


def run_to_run(phi_hat, ks=(1, 3), rbo_p=0.9, rbo_depth=10):
    """Mean pairwise agreement among the R runs of the same instance (no reference needed)."""
    N, R, d = phi_hat.shape
    out = {}
    for k in ks:
        te = topk_mask(phi_hat, k).astype(float)
        inter = np.einsum("nrd,nsd->nrs", te, te)
        out[f"pair_jac{k}"] = _pairs_mean(inter / (2 * k - inter))
        out[f"pair_same{k}"] = _pairs_mean((inter == k).astype(float))
    u = phi_hat / np.maximum(np.linalg.norm(phi_hat, axis=-1, keepdims=True), 1e-12)
    out["pair_cos"] = _pairs_mean(np.einsum("nrd,nsd->nrs", u, u))
    rk = np.argsort(np.argsort(-np.abs(phi_hat), axis=-1), axis=-1).astype(float)
    rk = rk - rk.mean(-1, keepdims=True)
    rk /= np.maximum(np.linalg.norm(rk, axis=-1, keepdims=True), 1e-12)
    out["pair_spearman"] = _pairs_mean(np.einsum("nrd,nsd->nrs", rk, rk))
    D = min(d, rbo_depth)
    rbo = 0.0
    for k in range(1, D + 1):
        te = topk_mask(phi_hat, k).astype(float)
        A = np.einsum("nrd,nsd->nrs", te, te) / k
        rbo = rbo + (1 - rbo_p) * rbo_p ** (k - 1) * _pairs_mean(A)
    out["pair_rbo"] = rbo / (1 - rbo_p ** D)  # normalised so that identical rankings give 1
    sgn = np.sign(phi_hat)
    out["pair_sign"] = _pairs_mean(np.einsum("nrd,nsd->nrs", sgn, sgn) / d * 0.5 + 0.5)
    out["sd_rel"] = np.sqrt((phi_hat.var(1, ddof=1) ** 1).sum(-1)) / np.maximum(np.linalg.norm(phi_hat.mean(1), axis=-1), 1e-12)
    return out

"""Per-run metrics against a reference attribution vector (Brief section 4). All functions are
vectorised: `ph` has shape (..., d), `ps` has shape (..., d) broadcastable against it (the reference)."""
import numpy as np


def _topk_idx(a, k):
    return np.argsort(-np.abs(a), axis=-1, kind="stable")[..., :k]


def cap_k(ph, ps, k=3):
    """Cap_k = sum_{i in top-k(phi_hat)} |phi*_i| / sum_{i in top-k(phi*)} |phi*_i|  (tie-robust)."""
    ps = np.broadcast_to(ps, ph.shape)
    num = np.take_along_axis(np.abs(ps), _topk_idx(ph, k), axis=-1).sum(-1)
    den = np.take_along_axis(np.abs(ps), _topk_idx(ps, k), axis=-1).sum(-1)
    return num / np.maximum(den, 1e-300)


def material_sign_error(ph, ps, frac=0.10):
    """True if some feature with |phi*_i| >= frac * ||phi*||_1 has sign(phi_hat_i) != sign(phi*_i)."""
    ps = np.broadcast_to(ps, ph.shape)
    mat = np.abs(ps) >= frac * np.abs(ps).sum(-1, keepdims=True)
    return (mat & (np.sign(ph) != np.sign(ps))).any(-1)


def topk_overlap(ph, ps, k=3):
    ps = np.broadcast_to(ps, ph.shape)
    a, b = _topk_idx(ph, k), _topk_idx(ps, k)
    return (a[..., :, None] == b[..., None, :]).any(-1).sum(-1) / k


def top1_agree(ph, ps):
    ps = np.broadcast_to(ps, ph.shape)
    return (np.argmax(np.abs(ph), -1) == np.argmax(np.abs(ps), -1)).astype(float)


def rbo(ph, ps, p=0.9):
    """Rank-biased overlap (Webber et al. 2010, extrapolated form for equal-length full rankings) of the
    |phi| rankings; 1 = identical ranking."""
    ps = np.broadcast_to(ps, ph.shape)
    d = ph.shape[-1]
    ra = np.argsort(np.argsort(-np.abs(ph), -1, kind="stable"), -1)
    rb = np.argsort(np.argsort(-np.abs(ps), -1, kind="stable"), -1)
    mr = np.maximum(ra, rb)
    X = np.stack([(mr < k).sum(-1) for k in range(1, d + 1)], -1).astype(float)  # overlap at depth k
    ks = np.arange(1, d + 1)
    return (X[..., -1] / d) * p ** d + ((1 - p) / p) * (X / ks * p ** ks).sum(-1)


def cosine(ph, ps):
    ps = np.broadcast_to(ps, ph.shape)
    return (ph * ps).sum(-1) / np.maximum(np.linalg.norm(ph, axis=-1) * np.linalg.norm(ps, axis=-1), 1e-300)


def rel_l2(ph, ps):
    ps = np.broadcast_to(ps, ph.shape)
    return np.linalg.norm(ph - ps, axis=-1) / np.maximum(np.linalg.norm(ps, axis=-1), 1e-300)


def residual_after_lead(ph, ps):
    """cosine and rel-L2 after removing the leading feature of phi* from both vectors."""
    ps = np.broadcast_to(ps, ph.shape)
    lead = np.argmax(np.abs(ps), -1)
    keep = np.ones(ph.shape, bool)
    np.put_along_axis(keep, lead[..., None], False, -1)
    d1 = ph.shape[-1] - 1
    a, b = ph[keep].reshape(ph.shape[:-1] + (d1,)), ps[keep].reshape(ph.shape[:-1] + (d1,))
    return cosine(a, b), rel_l2(a, b)


def all_vs_ref(ph, ps, k=3):
    cs, rl = residual_after_lead(ph, ps)
    return {"cap3": cap_k(ph, ps, 3), "cap1": cap_k(ph, ps, 1), "cap5": cap_k(ph, ps, 5), "cap10": cap_k(ph, ps, min(10, ph.shape[-1] - 1)),
            "sign_err": material_sign_error(ph, ps).astype(float), "top1": top1_agree(ph, ps),
            "ov3": topk_overlap(ph, ps, 3), "rbo": rbo(ph, ps), "cos": cosine(ph, ps),
            "rel_l2": rel_l2(ph, ps), "cos_res": cs, "rel_l2_res": rl}


def adequate_flags(cap3, sign_err, cap_thr=0.95):
    """Per run: Cap_3 >= thr and no material sign error."""
    return ((cap3 >= cap_thr) & (sign_err == 0)).astype(float)

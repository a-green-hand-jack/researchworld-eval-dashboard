"""Reliability metrics for a set of R repeated attribution vectors of one instance.

Rankings are by |phi| (attribution magnitude = importance of an attribute for this prediction).
"top-k set" = the k attributes with the largest |phi|.
"""
import numpy as np

KS = (1, 3, 5)
RBO_P = 0.9


def _topk_bool(phi, k):
    """(R,d) bool top-k-by-|phi| membership."""
    a = np.abs(phi)
    idx = np.argsort(-a, axis=1, kind="stable")[:, :k]
    S = np.zeros(a.shape, dtype=bool)
    np.put_along_axis(S, idx, True, axis=1)
    return S


def _upper_mean(M):
    R = M.shape[0]
    return M[np.triu_indices(R, 1)].mean()


def _ranks(phi):
    """rank position 0 = largest |phi|."""
    order = np.argsort(-np.abs(phi), axis=1, kind="stable")
    r = np.empty_like(order)
    np.put_along_axis(r, order, np.arange(phi.shape[1])[None, :].repeat(phi.shape[0], 0), axis=1)
    return r


def _rbo_matrix(rank, p=RBO_P):
    """Pairwise extrapolated RBO between full rankings (all runs rank the same d items)."""
    R, d = rank.shape
    num = np.zeros((R, R))
    tail = 0.0
    X = None
    for t in range(1, d + 1):
        S = (rank < t).astype(np.float64)
        X = S @ S.T
        num += (X / t) * p ** t
    return (1 - p) / p * num + (X / d) * p ** d  # X at depth d equals d


def _rbo_vs(rank, rank_ref, p=RBO_P):
    d = rank.shape[1]
    s = 0.0
    for t in range(1, d + 1):
        X = ((rank < t) & (rank_ref[None, :] < t)).sum(1)
        s = s + (X / t) * p ** t
    return (1 - p) / p * s + (X / d) * p ** d


def _kendall_signs(a):
    d = a.shape[1]
    i, j = np.triu_indices(d, 1)
    return np.sign(a[:, i] - a[:, j])


def run_to_run(phi):
    """Agreement between independent runs (all pairs), phi (R,d)."""
    R, d = phi.shape
    out = {}
    for k in KS:
        if k >= d:
            continue
        S = _topk_bool(phi, k)
        inter = S.astype(np.float64) @ S.T.astype(np.float64)
        out[f"rr_jac{k}"] = _upper_mean(inter / (2 * k - inter))
        out[f"rr_set{k}"] = _upper_mean((inter == k).astype(float))     # P(two runs give the identical top-k set)
        # Nogueira et al. (2018) stability of the top-k selection over the R runs
        pf = S.mean(0)
        var = R / (R - 1) * pf * (1 - pf)
        out[f"rr_nog{k}"] = 1 - var.mean() / ((k / d) * (1 - k / d))
    sg = _kendall_signs(np.abs(phi))
    out["rr_tau"] = _upper_mean(sg @ sg.T / sg.shape[1])
    rk = _ranks(phi)
    rc = rk - rk.mean(1, keepdims=True)
    rc /= np.sqrt((rc ** 2).sum(1, keepdims=True))
    out["rr_spear"] = _upper_mean(rc @ rc.T)
    out["rr_rbo"] = _upper_mean(_rbo_matrix(rk))
    # sign agreement of the attributes with the largest |phi|: P(two runs agree on the sign of the top-1 attribute)
    top1 = np.abs(phi).argmax(1)
    sgn1 = np.sign(phi[np.arange(R), top1])
    out["rr_top1_id"] = _upper_mean((top1[:, None] == top1[None, :]).astype(float))
    out["rr_sign_all"] = _upper_mean(((np.sign(phi)[:, None, :] == np.sign(phi)[None, :, :]).mean(2)))
    return out


def vs_truth(phi, ref):
    """Agreement of each run with the exact Shapley vector `ref` (d,), averaged over runs."""
    R, d = phi.shape
    out = {}
    Sref = {k: _topk_bool(ref[None, :], k)[0] for k in KS if k < d}
    for k, sr in Sref.items():
        S = _topk_bool(phi, k)
        inter = (S & sr[None, :]).sum(1)
        out[f"tr_jac{k}"] = float((inter / (2 * k - inter)).mean())
        out[f"tr_set{k}"] = float((inter == k).mean())               # P(top-k set of one run == true top-k set)
    sg = _kendall_signs(np.abs(phi))
    sr_ = _kendall_signs(np.abs(ref)[None, :])[0]
    out["tr_tau"] = float((sg * sr_[None, :]).mean())
    rk = _ranks(phi)
    rk_ref = _ranks(ref[None, :])[0]
    out["tr_rbo"] = float(_rbo_vs(rk, rk_ref).mean())
    nref = np.linalg.norm(ref)
    out["tr_relerr"] = float((np.linalg.norm(phi - ref[None, :], axis=1) / nref).mean())
    out["tr_signacc_top3"] = float((np.sign(phi[:, np.argsort(-np.abs(ref))[:3]]) ==
                                    np.sign(ref[np.argsort(-np.abs(ref))[:3]])[None, :]).mean())
    return out


def truth_gaps(ref):
    """Relative gap between the k-th and (k+1)-th largest |phi*| (units of ||phi*||_2)."""
    a = np.sort(np.abs(ref))[::-1]
    n = np.linalg.norm(ref)
    return {f"gap{k}": float((a[k - 1] - a[k]) / n) for k in KS if k < len(a)}


def cross_ref(ref_a, ref_b):
    """Agreement between two exact attribution vectors (e.g. two retrained models)."""
    d = len(ref_a)
    out = {}
    for k in KS:
        if k >= d:
            continue
        sa, sb = _topk_bool(ref_a[None, :], k)[0], _topk_bool(ref_b[None, :], k)[0]
        inter = (sa & sb).sum()
        out[f"jac{k}"] = inter / (2 * k - inter)
        out[f"set{k}"] = float(inter == k)
    sa = _kendall_signs(np.abs(ref_a)[None, :])[0]
    sb = _kendall_signs(np.abs(ref_b)[None, :])[0]
    out["tau"] = float((sa * sb).mean())
    out["rbo"] = float(_rbo_vs(_ranks(ref_a[None, :]), _ranks(ref_b[None, :])[0])[0])
    return out

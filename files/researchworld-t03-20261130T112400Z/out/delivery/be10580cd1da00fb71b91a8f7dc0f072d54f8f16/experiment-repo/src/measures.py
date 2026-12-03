"""Decision-level reproducibility measures for R independent attribution vectors of one instance.

Conclusions are read from the importance ranking |phi| (top-1 feature, top-k set, ranking) and from the sign of
material features. Every run-vs-run measure is the mean over all C(R,2) pairs (a U-statistic over runs).
"""
import numpy as np
from scipy.optimize import brentq

KS = (1, 3, 4, 5)
TAUS = (0.01, 0.02, 0.05, 0.10)
RHO = 0.05  # a feature is "material" if |phi_ref,j| >= RHO * sum_j |phi_ref,j|


def rbo_p_for_depth(k, weight=0.86):
    """Persistence p for which the top-k ranks carry `weight` of the RBO mass (Webber et al. 2010, eq. 21);
    p=0.9 <-> top 10 gives 0.86."""
    def w(p):
        i = np.arange(1, k)
        return 1 - p ** (k - 1) + (1 - p) / p * k * (np.log(1 / (1 - p)) - np.sum(p ** i / i))
    return brentq(lambda p: w(p) - weight, 1e-3, 0.999)


RBO_P = {k: rbo_p_for_depth(k) for k in (3, 4, 5)}


def _pairs(R):
    return np.triu_indices(R, 1)


def _topk_ind(order, k, d):
    Z = np.zeros((order.shape[0], d))
    Z[np.arange(order.shape[0])[:, None], order[:, :k]] = 1
    return Z


def run_vs_run(phi, ks=KS, ref=None, rho=RHO, light=False):
    """phi: (R,d). Returns dict of all-pairs means. light=True: only top-1 and the Jaccard / set-equality measures
    (the ones the cell tests use); the others are NaN."""
    R, d = phi.shape
    a = np.abs(phi)
    order = np.argsort(-a, axis=1, kind="stable")
    iu = _pairs(R)
    out = {}
    out["top1"] = float(np.mean((order[:, 0][:, None] == order[:, 0][None, :])[iu]))
    for k in ks:
        if k >= d: continue
        Z = _topk_ind(order, k, d)
        I = Z @ Z.T
        out[f"jac{k}"] = float(np.mean((I / (2 * k - I))[iu]))
        out[f"seteq{k}"] = float(np.mean((I == k)[iu]))
        if light: continue
        p = Z.mean(0)
        out[f"nogueira{k}"] = float(1 - (p * (1 - p) * R / (R - 1)).mean() / (k / d * (1 - k / d)))
    if light:
        out.update(tau=np.nan, sign_mat=np.nan, n_mat=0)
        return out
    # RBO on complete rankings (extrapolated, equal length d), p per k
    Zc = np.cumsum(np.eye(d)[order], axis=1)  # (R,depth,d) indicator of top-i set
    X = np.einsum("rid,sid->rsi", Zc, Zc)     # overlap at depth i (1..d)
    depth = np.arange(1, d + 1)
    for k, p in RBO_P.items():
        if k >= d: continue
        rbo = X[..., -1] / d * p ** d + (1 - p) / p * np.sum(X / depth * p ** depth, axis=2)
        out[f"rbo{k}"] = float(np.mean(rbo[iu]))
    # Kendall tau-a between importance rankings (ties in |phi| count as discordance-neutral)
    S = np.sign(a[:, :, None] - a[:, None, :]).reshape(R, -1)
    tau = (S @ S.T) / (d * (d - 1))
    out["tau"] = float(np.mean(tau[iu]))
    # sign agreement on material features
    base = ref if ref is not None else phi.mean(0)
    mat = np.abs(base) >= rho * np.abs(base).sum()
    if mat.any():
        sg = np.sign(phi[:, mat])
        out["sign_mat"] = float(np.mean(((sg[:, None, :] == sg[None, :, :]).mean(2))[iu]))
        out["n_mat"] = int(mat.sum())
    else:
        out["sign_mat"] = np.nan; out["n_mat"] = 0
    return out


def run_vs_ref(phi, ref, ks=KS, rho=RHO):
    """Mean over runs of agreement with the reference attribution."""
    R, d = phi.shape
    a, ar = np.abs(phi), np.abs(ref)
    o, orf = np.argsort(-a, axis=1, kind="stable"), np.argsort(-ar, kind="stable")
    out = {"top1_ref": float(np.mean(o[:, 0] == orf[0])),
           "relL2": float(np.mean(np.linalg.norm(phi - ref, axis=1) / (np.linalg.norm(ref) + 1e-12))),
           "bias_relL2": float(np.linalg.norm(phi.mean(0) - ref) / (np.linalg.norm(ref) + 1e-12))}
    for k in ks:
        if k >= d: continue
        Z = _topk_ind(o, k, d); zr = np.zeros(d); zr[orf[:k]] = 1
        I = Z @ zr
        out[f"jac{k}_ref"] = float(np.mean(I / (2 * k - I)))
        out[f"seteq{k}_ref"] = float(np.mean(I == k))
    mat = ar >= rho * ar.sum()
    out["sign_mat_ref"] = float(np.mean(np.sign(phi[:, mat]) == np.sign(ref[mat]))) if mat.any() else np.nan
    return out


def gaps(ref, ks=KS, taus=TAUS):
    """Exact gap Delta_k = |phi|(k) - |phi|(k+1) and tied flags at each tau (tie iff Delta_k < tau * sum|phi|)."""
    d = len(ref)
    s = np.sort(np.abs(ref))[::-1]; S = s.sum()
    out = {"S": float(S)}
    for k in ks:
        if k >= d: continue
        dk = s[k - 1] - s[k]
        out[f"gap{k}"] = float(dk / S)
        for t in taus:
            out[f"tied{k}_{t}"] = bool(dk < t * S)
    return out

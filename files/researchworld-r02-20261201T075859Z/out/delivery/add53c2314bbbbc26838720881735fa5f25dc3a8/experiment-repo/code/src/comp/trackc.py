"""Track C: label-set conformal on softmax outputs; geometry scores = distance(e_k, p_hat).

P5: for any score that is a decreasing function of p_k alone, the set at fixed x is a top-k set of p_hat and the
score reduces to LAC (constant threshold on p_k).  TV, Hellinger, KL(e_k||p) are such scores (exact).
L2 gives the x-adaptive rule  p_k >= (1+||p||^2-q)/2.  Linf, ILR/CLR-norm (with eps) depend on other coordinates.
"""
import numpy as np
from . import geometry as G
from .conformal import conf_quantile


def label_scores(name, P, eps=1e-4, rng=None, lam=0.01, kreg=2):
    """(n,K) array s[i,k] = score of label k at x_i."""
    n, K = P.shape
    P = np.clip(P, 1e-12, None)
    P = P / P.sum(1, keepdims=True)
    E = np.eye(K)
    if name == "LAC" or name == "TV" or name == "L1":
        return 1 - P  # TV = 1 - p_k ; L1 = 2(1-p_k)
    if name == "Hel":
        return np.sqrt(((np.sqrt(E)[None] - np.sqrt(P)[:, None, :]) ** 2).sum(-1))
    if name == "KL":
        return -np.log(P)
    if name == "L2":
        return np.sqrt(((E[None] - P[:, None, :]) ** 2).sum(-1))
    if name == "Linf":
        return np.abs(E[None] - P[:, None, :]).max(-1)
    if name.startswith("ilr") or name.startswith("clr"):
        Ye = G.replace_zeros(E, eps)  # (K,K)
        zp = G.ilr(P)  # (n,K-1)
        ze = G.ilr(Ye)  # (K,K-1)
        diff = ze[None] - zp[:, None, :]
        if name == "ilrL2":
            return np.sqrt((diff ** 2).sum(-1))
        if name == "ilrLinf":
            return np.abs(diff).max(-1)
        if name == "ilrL1":
            return np.abs(diff).sum(-1)
    if name in ("APS", "RAPS"):
        order = np.argsort(-P, axis=1)
        Ps = np.take_along_axis(P, order, 1)
        cs = np.cumsum(Ps, 1)
        U = rng.uniform(size=(n, K)) if rng is not None else np.ones((n, K))
        sc_sorted = cs - U * Ps  # randomised: mass strictly above + U * p_k
        if name == "RAPS":
            ranks = np.arange(1, K + 1)[None]
            sc_sorted = sc_sorted + lam * np.maximum(ranks - kreg, 0)
        S = np.empty_like(sc_sorted)
        np.put_along_axis(S, order, sc_sorted, 1)
        return S
    raise ValueError(name)


METHODS = ["LAC", "L1", "Hel", "KL", "L2", "Linf", "ilrL2_1e-2", "ilrL2_1e-4", "ilrL2_1e-6", "ilrLinf_1e-4", "ilrL1_1e-4",
           "APS", "RAPS_0.01_5", "RAPS_0.1_2", "classwise_LAC", "clustered_LAC_5"]


def scores_for(method, P, rng):
    if method.startswith("ilr"):
        nm, e = method.split("_")
        return label_scores(nm, P, eps=float(e))
    if method.startswith("RAPS"):
        _, lam, kr = method.split("_")
        return label_scores("RAPS", P, rng=rng, lam=float(lam), kreg=int(kr))
    if method == "APS":
        return label_scores("APS", P, rng=rng)
    if method in ("classwise_LAC",) or method.startswith("clustered_LAC"):
        return label_scores("LAC", P)
    return label_scores(method, P)


def clustered_q(sc, yc, K, alpha, M, rng, levels=(0.5, 0.6, 0.7, 0.8, 0.9)):
    """Clustered conformal (Ding et al. 2023), LAC score: classes embedded by quantiles of their calibration scores
    (half of the calibration set), k-means into M clusters, cluster-wise split-conformal quantile from the other half.
    Returns a per-class threshold vector (K,)."""
    from sklearn.cluster import KMeans
    n = len(sc)
    perm = rng.permutation(n)
    h1, h2 = perm[: n // 2], perm[n // 2:]
    emb = np.array([np.quantile(sc[h1][yc[h1] == k], levels) if (yc[h1] == k).sum() >= 1 else np.full(len(levels), np.nan) for k in range(K)])
    emb = np.where(np.isnan(emb), np.nanmean(emb, 0), emb)
    lab = KMeans(M, n_init=10, random_state=int(rng.integers(1 << 30))).fit_predict(emb)
    qc = np.array([conf_quantile(sc[h2][np.isin(yc[h2], np.where(lab == c)[0])], alpha) for c in range(M)])
    return qc[lab]


def eval_sets(S_te, y_te, q, P_te, alpha=0.1):
    """q scalar or (K,) classwise. Returns metrics dict."""
    qk = np.asarray(q)
    inset = S_te <= (qk if qk.ndim == 0 else qk[None, :])
    size = inset.sum(1)
    cov = inset[np.arange(len(y_te)), y_te]
    K = P_te.shape[1]
    bins = [(1, 1), (2, 2), (3, 4), (5, K)]
    ssc = []
    for lo, hi in bins:
        m = (size >= lo) & (size <= hi)
        if m.sum() >= 50:
            ssc.append(cov[m].mean())
    cc = np.array([cov[y_te == k].mean() for k in range(K)])
    return dict(cov=cov.mean(), size=size.mean(), empty=(size == 0).mean(), ssc_min=min(ssc) if ssc else np.nan,
                cc_min=cc.min(), cc_gap=(1 - alpha) - cc.min(), cc_mad=np.abs(cc - (1 - alpha)).mean(), top1_size=(size == 1).mean(),
                **{f"ssc_{lo}_{hi}": (cov[(size >= lo) & (size <= hi)].mean() if ((size >= lo) & (size <= hi)).sum() >= 50 else np.nan) for lo, hi in bins},
                **{f"frac_{lo}_{hi}": ((size >= lo) & (size <= hi)).mean() for lo, hi in bins})


def run_split(P, y, n_cal, rng, alpha=0.1, methods=METHODS):
    n = len(y)
    perm = rng.permutation(n)
    ic, it = perm[:n_cal], perm[n_cal:]
    rows = []
    for m in methods:
        S = scores_for(m, P, rng)  # same rng stream: randomisation drawn once per call
        sc = S[ic, y[ic]]
        if m == "classwise_LAC":
            q = np.array([conf_quantile(sc[y[ic] == k], alpha) for k in range(P.shape[1])])
        elif m.startswith("clustered_LAC"):
            q = clustered_q(sc, y[ic], P.shape[1], alpha, int(m.split("_")[-1]), rng)
        else:
            q = conf_quantile(sc, alpha)
        r = eval_sets(S[it], y[it], q, P[it], alpha)
        inset = S[it] <= (q if np.ndim(q) == 0 else np.asarray(q)[None, :])
        if m == "LAC":
            ref_sets = inset
        r["frac_same_sets_as_LAC"] = (inset == ref_sets).all(1).mean()
        r["method"] = m
        rows.append(r)
    return rows

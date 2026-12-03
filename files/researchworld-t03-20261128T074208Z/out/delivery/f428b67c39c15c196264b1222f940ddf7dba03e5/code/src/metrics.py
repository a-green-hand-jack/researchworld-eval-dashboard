"""Decision-level read-outs. Rankings use |phi| (magnitude) unless stated. All functions are vectorised over
leading axes: phi has shape (..., d)."""
import numpy as np
from math import comb

def topk_mask(phi, k):
    """boolean mask of the k largest |phi| along the last axis (ties broken by index, deterministic)."""
    order = np.argsort(-np.abs(phi), axis=-1, kind="stable")[..., :k]
    m = np.zeros(phi.shape, bool)
    np.put_along_axis(m, order, True, axis=-1)
    return m

def topk_equal(phi, ref, k):
    """phi (..., d), ref broadcastable (..., d): exact top-k set equality, bool (...)."""
    return (topk_mask(phi, k) == topk_mask(ref, k)).all(-1)

def topk_eps_correct(phi, ref, k, eps=0.1):
    """top-k set of phi is correct up to near-ties at the cut of ref: every feature with |ref| >= c(1+eps) is in,
    every feature with |ref| <= c(1-eps) is out, c = mid-point between k-th and (k+1)-th |ref|."""
    a = np.sort(np.abs(ref), axis=-1)[..., ::-1]
    c = 0.5 * (a[..., k - 1] + a[..., k])
    T = topk_mask(phi, k); r = np.abs(ref)
    must_in = r >= (c[..., None] * (1 + eps)); must_out = r <= (c[..., None] * (1 - eps))
    return (~(must_in & ~T)).all(-1) & (~(must_out & T)).all(-1)

def topk_sign_ok(phi, ref, k):
    """signs of phi agree with ref on ref's top-k features (all k)."""
    m = topk_mask(ref, k)
    return ((np.sign(phi) == np.sign(ref)) | ~m).all(-1)

def rel_l2(phi, ref):
    return np.linalg.norm(phi - ref, axis=-1) / np.linalg.norm(ref, axis=-1)

def pair_agreement(phi, k):
    """phi (R, d): unbiased estimate of P[two independent runs give the same top-k set] from R runs."""
    M = topk_mask(phi, k); R = len(M)
    keys = M.dot(1 << np.arange(M.shape[1], dtype=object)) if M.shape[1] > 62 else M.astype(np.int64).dot(1 << np.arange(M.shape[1], dtype=np.int64))
    _, cnt = np.unique(keys, return_counts=True)
    return float((cnt * (cnt - 1)).sum() / (R * (R - 1)))

def nogueira(phi, k):
    """Nogueira et al. (2018) chance-corrected stability of the top-k sets over R runs; phi (R, d). 1 = identical, 0 = chance."""
    M = topk_mask(phi, k).astype(float); R, d = M.shape
    p = M.mean(0); s2 = R / (R - 1) * p * (1 - p)
    q = k / d
    return float(1 - s2.mean() / (q * (1 - q)))

def rbo_ext(a, b, p=0.9):
    """Rank-biased overlap (Webber et al. 2010), extrapolated (RBO_ext) for two full rankings of the same d items.
    a, b: 1-D arrays of scores; rank by |score| desc."""
    ra = np.argsort(-np.abs(a), kind="stable"); rb = np.argsort(-np.abs(b), kind="stable"); d = len(ra)
    seen_a = np.zeros(d, bool); seen_b = np.zeros(d, bool); overlap = 0; s = 0.0
    for i in range(d):
        x, y = ra[i], rb[i]
        if x == y: overlap += 1
        else:
            overlap += int(seen_b[x]) + int(seen_a[y])
        seen_a[x] = True; seen_b[y] = True
        s += (overlap / (i + 1)) * p ** (i + 1)
    A_d = overlap / d
    return (1 - p) / p * s + A_d * p ** d

def rbo_to_ref(phi, ref, p=0.9):
    """phi (R, d) against ref (d,) -> (R,)."""
    return np.array([rbo_ext(x, ref, p) for x in phi])

def chance_topk(d, k):
    return 1.0 / comb(d, k)

def clopper_pearson(x, n, alpha=0.05):
    from scipy.stats import beta
    lo = 0.0 if x == 0 else beta.ppf(alpha / 2, x, n - x + 1)
    hi = 1.0 if x == n else beta.ppf(1 - alpha / 2, x + 1, n - x)
    return lo, hi

def cluster_boot(values, n_boot=2000, seed=0, stat=np.mean):
    """Cluster bootstrap over instances (axis 0) AND model seeds (axis 1) of a (n_inst, n_seed) array
    (nan allowed -> nan-mean of the resampled cells). Returns (point, lo, hi) 95% percentile CI."""
    v = np.asarray(values, float); n, s = v.shape; rng = np.random.RandomState(seed)
    est = np.empty(n_boot)
    for b in range(n_boot):
        i = rng.randint(n, size=n); j = rng.randint(s, size=s)
        est[b] = np.nanmean(v[np.ix_(i, j)])
    return float(np.nanmean(v)), float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))

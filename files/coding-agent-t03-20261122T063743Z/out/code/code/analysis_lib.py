"""Vectorised metric helpers and bootstrap utilities for the analysis scripts."""
import sys
sys.path.insert(0, "/work/code")
import numpy as np
from scipy.stats import rankdata

KS = (1, 3, 5, 10)

def tops(phi, kmax=10):
    """phi (R, d) -> (R, kmax) indices of the top-|phi| features (stable ties by index)."""
    kmax = min(kmax, phi.shape[-1])
    return np.argsort(-np.abs(phi), axis=-1, kind="stable")[..., :kmax]

def overlap(a, b, k):
    """a, b: (..., kmax) rank lists -> |top_k(a) ∩ top_k(b)| / k."""
    A, B = a[..., :k], b[..., :k]
    return (A[..., :, None] == B[..., None, :]).any(-1).sum(-1) / k

def rbo_ext_vec(a, b, p=0.9):
    """Extrapolated RBO (Webber et al. 2010, Eq. 32) for rankings a, b of equal length k (no ties). Vectorised over leading dims."""
    k = a.shape[-1]
    agree = np.zeros(a.shape[:-1] + (k,))
    for i in range(1, k + 1):
        agree[..., i - 1] = (a[..., :i, None] == b[..., None, :i]).any(-1).sum(-1)
    depth = np.arange(1, k + 1)
    s = (agree / depth * p ** depth).sum(-1)
    return agree[..., -1] / k * p ** k + (1 - p) / p * s

def ks_for(d):
    return [k for k in KS if (k < d if k == 10 else True) and k <= d and (k != 10 or d >= 12)]

def pairwise_metrics(phi):
    """phi (R, d) -> dict of mean pairwise agreement over all R(R-1)/2 run pairs."""
    R, d = phi.shape
    iu, ju = np.triu_indices(R, 1)
    T = tops(phi)
    out = {}
    for k in ks_for(d):
        o = overlap(T[iu], T[ju], k)
        out[f"ov{k}"] = o.mean()
        if k == 3:
            out["eq3"] = (o == 1).mean()
    out["rbo"] = rbo_ext_vec(T[iu], T[ju]).mean()
    return out

def ref_metrics(phi, ref):
    """phi (R, d), ref (d,) -> dict of mean over runs of single-run agreement with reference."""
    R, d = phi.shape
    T = tops(phi); Tr = np.broadcast_to(tops(ref[None, :])[0], T.shape)
    out = {}
    for k in ks_for(d):
        out[f"ov{k}"] = overlap(T, Tr, k).mean()
    out["eq3"] = (overlap(T, Tr, 3) == 1).mean()
    out["rbo"] = rbo_ext_vec(T, Tr).mean()
    out["rel_l2"] = (np.linalg.norm(phi - ref, axis=1) / (np.linalg.norm(ref) + 1e-12)).mean()
    t3 = Tr[0, :3]
    out["sign3"] = (np.sign(phi[:, t3]) == np.sign(ref[t3])).mean()
    return out

def boot_idx(n, B=5000, seed=0):
    return np.random.RandomState(seed).randint(0, n, size=(B, n))

def boot_ci(x, B=5000, seed=0, idx=None):
    """Mean and 95% percentile bootstrap CI over instances (x: (N,))."""
    x = np.asarray(x, float)
    if idx is None: idx = boot_idx(len(x), B, seed)
    m = x[idx].mean(1)
    return x.mean(), np.percentile(m, 2.5), np.percentile(m, 97.5)

def verdict(lo, hi, tau=0.9):
    return "reliable" if lo >= tau else ("unreliable" if hi < tau else "inconclusive")

def auroc(score, label):
    """Mann-Whitney AUROC with average ranks (ties handled)."""
    label = np.asarray(label, bool); n1 = label.sum(); n0 = (~label).sum()
    if n1 == 0 or n0 == 0: return np.nan
    r = rankdata(score)
    return (r[label].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)

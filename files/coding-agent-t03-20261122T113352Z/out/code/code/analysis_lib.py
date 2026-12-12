"""Metrics and loaders for the analysis (all pure numpy)."""
import os, glob, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RES, DATASETS, MODELS

BOOT = 2000
D_OF = {"german": 20, "pima": 8, "gmsc": 10, "acs_income": 10, "acs_pubcov": 19, "arrhythmia": 262}


def load_runs(exp, ds, kind, ms=0, c=0, mode="fixed", B=100):
    """Concatenate instance chunks -> dict(phi (N,R,d), rows (N,R), inst, exhaustive, M_nom) or None."""
    pat = os.path.join(RES, "runs", exp, f"{ds}_{kind}_s{ms}_c{c}_{mode}{B}_i*.npz")
    files = sorted(glob.glob(pat), key=lambda p: int(p.split("_i")[-1].split("-")[0]))
    if not files:
        return None
    zs = [np.load(f) for f in files]
    return dict(phi=np.concatenate([z["phi"] for z in zs]).astype(np.float64),
                rows=np.concatenate([z["rows"] for z in zs]),
                secs=np.concatenate([z["secs"] for z in zs]),
                inst=np.concatenate([z["inst"] for z in zs]),
                exhaustive=bool(zs[0]["exhaustive"]), M_nom=int(zs[0]["M_nom"]), nfiles=len(files))


def load_ref(ds, kind):
    """Reference attribution per instance. Returns dict(ref (N,d), kind str, se (N,d) or None, exact (N,d) or None...)."""
    files = sorted(glob.glob(os.path.join(RES, "runs", "ref", f"{ds}_{kind}_s0_c0__i*.npz")),
                   key=lambda p: int(p.split("_i")[-1].split("-")[0]))
    if not files:
        return None
    zs = [np.load(f) for f in files]
    cat = lambda k: np.concatenate([z[k] for z in zs])
    ex, tr, pm, pb = cat("ref_exact"), cat("ref_tree"), cat("ref_perm"), cat("ref_perm_batches")
    se = pb.std(axis=1, ddof=1) / np.sqrt(pb.shape[1])
    out = dict(perm=pm, perm_se=se, exact=ex, tree=tr, fx=cat("fx"), base=cat("base"), inst=cat("inst"))
    d = pm.shape[1]
    if not np.isnan(ex).any():
        out["ref"], out["kind"] = ex, "exact-enum"
    elif not np.isnan(tr).any():
        out["ref"], out["kind"] = tr, "exact-tree"
    else:
        out["ref"], out["kind"] = pm, "perm-100"
    return out


def topk_mask(phi, k):
    """boolean membership of the top-k |phi| (stable ties by index) along the last axis."""
    order = np.argsort(-np.abs(phi), axis=-1, kind="stable")[..., :k]
    m = np.zeros(phi.shape, dtype=bool)
    np.put_along_axis(m, order, True, axis=-1)
    return m


def pair_overlap(phi, k):
    """per-instance mean over all run pairs of |A_k ∩ A_k'|/k.  phi (N,R,d) -> (N,)"""
    S = topk_mask(phi, k).astype(np.float64)
    G = np.einsum("nrd,nsd->nrs", S, S) / k
    R = phi.shape[1]
    iu = np.triu_indices(R, 1)
    return G[:, iu[0], iu[1]].mean(1)


def pair_overlap_matrix(phiA, phiB, k):
    """overlap between every run of A and every run of B (same instances). (N,Ra,Rb)"""
    SA, SB = topk_mask(phiA, k).astype(float), topk_mask(phiB, k).astype(float)
    return np.einsum("nrd,nsd->nrs", SA, SB) / k


def ref_overlap(phi, ref, k):
    """per-instance mean overlap between each run's top-k and the reference's top-k. (N,)"""
    SA = topk_mask(phi, k).astype(float)
    SR = topk_mask(ref, k).astype(float)
    return (np.einsum("nrd,nd->nr", SA, SR) / k).mean(1)


def rms_pair(phi):
    """sqrt( mean over instances,pairs of ||phi_r-phi_s||^2/d ); also per-instance mean sq diff (N,)"""
    N, R, d = phi.shape
    diff2 = ((phi[:, :, None, :] - phi[:, None, :, :]) ** 2).sum(-1) / d
    iu = np.triu_indices(R, 1)
    per = diff2[:, iu[0], iu[1]].mean(1)
    return per


def rel_err(phi, ref):
    """per-instance mean over runs of ||phi_r - ref|| / ||ref||. (N,)"""
    return (np.linalg.norm(phi - ref[:, None, :], axis=-1) / np.linalg.norm(ref, axis=-1)[:, None]).mean(1)


def ranks_abs(phi):
    return np.argsort(np.argsort(-np.abs(phi), axis=-1, kind="stable"), axis=-1)  # 0 = largest


def spearman_pairs(phi):
    rk = ranks_abs(phi).astype(float)
    rk = rk - rk.mean(-1, keepdims=True)
    rk /= np.linalg.norm(rk, axis=-1, keepdims=True) + 1e-12
    G = np.einsum("nrd,nsd->nrs", rk, rk)
    iu = np.triu_indices(phi.shape[1], 1)
    return G[:, iu[0], iu[1]].mean(1)


def rbo_pairs(phi, p=0.9, depth=10):
    """Extrapolated rank-biased overlap (Webber et al. 2010, eq. 32) between full rankings of |phi|, evaluated at
    depth l=min(depth,d): RBO_ext = X_l/l * p^l + (1-p)/p * sum_{i<=l} X_i/i * p^i   (equal-length lists)."""
    N, R, d = phi.shape
    l = min(depth, d)
    rk = ranks_abs(phi)
    iu = np.triu_indices(R, 1)
    tot = np.zeros((N, len(iu[0])))
    for i in range(1, l + 1):
        S = (rk < i).astype(float)
        X = np.einsum("nrd,nsd->nrs", S, S)[:, iu[0], iu[1]]
        tot += (1 - p) / p * (X / i) * p ** i
        if i == l:
            tot += X / l * p ** l
    return tot.mean(1)


def nogueira(phi, k):
    """Nogueira et al. (2018) stability of the top-k selection across the R runs, per instance. (N,)"""
    N, R, d = phi.shape
    S = topk_mask(phi, k).astype(float)
    pf = S.mean(1)  # (N,d)
    s2 = R / (R - 1) * pf * (1 - pf)
    kbar = k
    return 1 - s2.mean(1) / ((kbar / d) * (1 - kbar / d))


def top1_agree(phi):
    return pair_overlap(phi, 1)


def boot_idx(N, B=BOOT, seed=0):
    rng = np.random.RandomState(seed)
    return rng.randint(0, N, size=(B, N))


def boot_ci(v, B=BOOT, seed=0, alpha=0.05):
    v = np.asarray(v, float)
    idx = boot_idx(len(v), B, seed)
    m = v[idx].mean(1)
    return v.mean(), np.quantile(m, alpha / 2), np.quantile(m, 1 - alpha / 2)


def verdict(lo, hi, T=0.9, det=False):
    if det:
        return "deterministic"
    if lo >= T:
        return "adequate"
    if hi < T:
        return "inadequate"
    return "inconclusive"

import numpy as np


def topk(phi, k):
    return np.argsort(-np.abs(phi), kind="stable")[:k]


def recovery(phi, ref, k):
    """fraction of the reference top-k set recovered"""
    return len(set(topk(phi, k)) & set(topk(ref, k))) / k


def exact_set(phi, ref, k):
    return float(set(topk(phi, k)) == set(topk(ref, k)))


def sign_agree(phi, ref, k):
    """sign of the reference top-k attributions reproduced (among reference top-k)"""
    t = topk(ref, k)
    return float(np.mean(np.sign(phi[t]) == np.sign(ref[t])))


def rel_l2(phi, ref):
    return float(np.linalg.norm(phi - ref) / (np.linalg.norm(ref) + 1e-12))


def rbo(a, b, p=0.9, depth=None):
    """Extrapolated RBO (Webber et al. 2010, eq. 32) between two full rankings (lists of item ids)."""
    k = len(a) if depth is None else depth
    sa, sb, x = set(), set(), []
    for i in range(k):
        sa.add(a[i]); sb.add(b[i]); x.append(len(sa & sb))
    x = np.array(x); dd = np.arange(1, k + 1)
    s = np.sum(p ** (dd - 1) * x / dd)
    return float((x[-1] / k) * p ** k + (1 - p) / p * s)


def rbo_phi(phi, ref, p=0.9, depth=None):
    return rbo(list(np.argsort(-np.abs(phi), kind="stable")), list(np.argsort(-np.abs(ref), kind="stable")), p, depth)


def nogueira(sets_bool):
    """Nogueira et al. 2018 stability for a [M, d] boolean matrix of selected-feature indicators."""
    Z = np.asarray(sets_bool, float); M, d = Z.shape
    pf = Z.mean(0); kbar = Z.sum(1).mean()
    s2 = M / (M - 1) * pf * (1 - pf)
    return float(1 - s2.mean() / ((kbar / d) * (1 - kbar / d)))


def topk_mask(phi, k):
    m = np.zeros(len(phi), bool); m[topk(phi, k)] = True; return m

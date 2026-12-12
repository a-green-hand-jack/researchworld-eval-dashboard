"""Pre-specified claim set, cluster bootstrap of claim margins (z, bootstrap probability)."""
import numpy as np
from . import bt
from .flip import PairClaim, TopKClaim

TOPK = (1, 3, 5, 10)


def claim_set(beta0, K, all_pairs=True, topk=TOPK, max_adj=9):
    """List of dicts describing claims that are true on the full data.
    types: top1 (A rank 1), topk (A in top k, A at rank<=k, k in 3,5,10), adj (rank i above rank i+1,
    i<=max_adj), pair (any A above B, A ranked above B)."""
    th = beta0[:K]
    order = np.argsort(-th)
    rank = np.empty(K, int); rank[order] = np.arange(1, K + 1)
    out = []
    out.append(dict(type="top1", A=int(order[0]), B=-1, k=1, rankA=1, rankB=-1))
    for k in topk:
        if k == 1 or k >= K:
            continue
        for r in range(1, k + 1):
            out.append(dict(type="topk", A=int(order[r - 1]), B=-1, k=k, rankA=r, rankB=-1))
    for i in range(1, min(max_adj, K - 1) + 1):
        out.append(dict(type="adj", A=int(order[i - 1]), B=int(order[i]), k=-1, rankA=i, rankB=i + 1))
    if all_pairs:
        for i in range(K):
            for j in range(i + 1, K):
                out.append(dict(type="pair", A=int(order[i]), B=int(order[j]), k=-1, rankA=i + 1, rankB=j + 1))
    return out


def make_claim(c):
    if c["type"] in ("top1", "topk"):
        return TopKClaim(c["A"], c["k"])
    return PairClaim(c["A"], c["B"])


def margins(claims, beta, K):
    return np.array([make_claim(c).margin(beta, K)[0] for c in claims])


def bootstrap_margins(design, M, lam, claims, B, rng, beta0=None, counts_scale=None):
    """Cluster bootstrap: resample clusters with replacement (multinomial weights), refit, evaluate
    every claim's margin.  Returns array (B, n_claims)."""
    nc = M.shape[0]
    out = np.empty((B, len(claims)))
    cl = [make_claim(c) for c in claims]
    # vectorise pair margins
    isp = np.array([c["type"] in ("adj", "pair") for c in claims])
    A = np.array([c["A"] for c in claims]); Bi = np.array([c["B"] for c in claims])
    for b in range(B):
        w = rng.multinomial(nc, np.full(nc, 1.0 / nc)).astype(float)
        cnt = (M.T @ w).reshape(-1, 3)
        s, N = bt.sN(cnt)
        beta = bt.fit(design, s, N, lam, beta0)
        th = beta[:design.K]
        g = np.empty(len(claims))
        g[isp] = th[A[isp]] - th[Bi[isp]]
        for i in np.where(~isp)[0]:
            g[i] = cl[i].margin(beta, design.K)[0]
        out[b] = g
    return out


def bootstrap_margins_iid(design, counts, lam, claims, B, rng, beta0=None):
    """Observation-level bootstrap (votes treated as independent): multinomial over cells."""
    n = int(counts.sum())
    p = (counts / counts.sum()).reshape(-1)
    out = np.empty((B, len(claims)))
    for b in range(B):
        cnt = rng.multinomial(n, p).astype(float).reshape(-1, 3)
        s, N = bt.sN(cnt)
        beta = bt.fit(design, s, N, lam, beta0)
        out[b] = margins(claims, beta, design.K)
    return out

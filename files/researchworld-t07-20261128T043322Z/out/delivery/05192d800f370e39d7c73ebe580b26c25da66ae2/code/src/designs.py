"""Fixed-size sampling designs over items. Each returns (I, pi) with sum(pi) == n and len(I) == n.

Selections use source data only (through `Src`, the per-source-set fit object), never the target.
 srs     : simple random sampling, pi = n/N
 strat   : items sorted by source-mean difficulty, n/2 equal strata, 2 per stratum (pi = 2/N_h)
 neyman  : defensive Neyman, pi = lam * n s_j/sum(s) + (1-lam) n/N, systematic PPS on a random permutation
 anchor  : K=n clusters of items (k-means on PCA of source response vectors), one random item per cluster
 info    : pi = defensive mixture with IRT information (random counterpart of metabench-style selection)
Deterministic selectors (anchor_det, info_det) return pi = None.
"""
import numpy as np
from sklearn.cluster import KMeans


def systematic_pps(pi, rng):
    N = len(pi)
    perm = rng.permutation(N)
    cum = np.cumsum(pi[perm])
    n = int(round(cum[-1]))
    u = rng.random()
    pos = u + np.arange(n)
    idx = np.searchsorted(cum, pos, side="right")
    return perm[np.minimum(idx, N - 1)]


def defensive_pi(w, n, lam=0.5):
    N = len(w)
    pn = n * w / w.sum()
    pi = lam * pn + (1 - lam) * n / N
    for _ in range(20):  # cap at 1 and renormalise
        pi = np.minimum(pi, 1.0)
        pi = pi * (n / pi.sum())
        if pi.max() <= 1.0 + 1e-12:
            break
    return np.minimum(pi, 1.0)


class Designs:
    def __init__(self, src, n, lam=0.5, seed=0):
        """src: object with p (source item means), s (residual sd), info (IRT information), Z (item embedding)."""
        self.src, self.n, self.lam = src, n, lam
        N = len(src.p)
        self.N = N
        rs = np.random.default_rng(seed)
        order = np.lexsort((rs.random(N), src.p))  # difficulty order, ties broken by fixed jitter
        H = n // 2
        self.strata = np.array_split(order, H)
        self.pi_strat = np.zeros(N)
        for blk in self.strata:
            self.pi_strat[blk] = 2.0 / len(blk)
        self.pi_neyman = defensive_pi(src.s + 1e-3, n, lam)
        self.pi_info = defensive_pi(src.info + 1e-3, n, lam)
        self._clusters = None

    def clusters(self):
        if self._clusters is None:
            km = KMeans(self.n, n_init=1, max_iter=30, random_state=0).fit(self.src.Z)
            lab = km.labels_
            # make sure no cluster is empty (k-means may merge): relabel contiguous
            self._clusters = [np.where(lab == k)[0] for k in range(self.n) if (lab == k).any()]
            self._km = km
        return self._clusters

    def draw(self, kind, rng):
        N, n = self.N, self.n
        if kind == "srs":
            return rng.choice(N, n, replace=False), np.full(N, n / N)
        if kind == "strat":
            I = np.concatenate([rng.choice(b, 2, replace=False) for b in self.strata])
            return I, self.pi_strat
        if kind == "neyman":
            return systematic_pps(self.pi_neyman, rng), self.pi_neyman
        if kind == "info":
            return systematic_pps(self.pi_info, rng), self.pi_info
        if kind == "anchor":
            cl = self.clusters()
            I = np.array([rng.choice(c) for c in cl])
            pi = np.zeros(N)
            for c in cl:
                pi[c] = 1.0 / len(c)
            return I, pi
        raise ValueError(kind)

    def deterministic(self, kind):
        n = self.n
        if kind == "anchor_det":
            cl = self.clusters()
            Z = self.src.Z
            I = []
            for c, k in zip(cl, range(len(cl))):
                ctr = Z[c].mean(0)
                I.append(c[np.argmin(((Z[c] - ctr) ** 2).sum(1))])
            return np.array(I), np.array([len(c) for c in cl], float) / self.N
        if kind == "info_det":
            return np.argsort(-self.src.info)[:n], None
        raise ValueError(kind)

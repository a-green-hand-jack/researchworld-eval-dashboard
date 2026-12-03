"""Treatment-assignment designs: Bernoulli(p), graph cluster randomisation (GCR), cluster partitions."""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp

from .graphs import Graph


def bernoulli(G: Graph, p: float, rng) -> np.ndarray:
    return (rng.random(G.n) < p).astype(float)


def ball_partition(G: Graph, radius: int, rng) -> np.ndarray:
    """Random ball-growing partition: repeatedly pick an unassigned node (random order) and
    assign its unassigned radius-r ball.  radius=0 gives singletons (= Bernoulli)."""
    n = G.n
    lab = -np.ones(n, dtype=np.int64)
    if radius == 0:
        return np.arange(n)
    A = G.A
    order = rng.permutation(n)
    c = 0
    indptr, ind = A.indptr, A.indices
    for s in order:
        if lab[s] >= 0:
            continue
        lab[s] = c
        frontier = [s]
        for _ in range(radius):
            nxt = []
            for u in frontier:
                nb = ind[indptr[u]:indptr[u + 1]]
                nb = nb[lab[nb] < 0]
                lab[nb] = c
                nxt.append(nb)
            frontier = np.concatenate(nxt) if nxt else []
            if len(frontier) == 0:
                break
        c += 1
    return lab


def louvain_partition(G: Graph, resolution: float, rng) -> np.ndarray:
    import networkx as nx
    H = nx.from_scipy_sparse_array(G.A)
    comms = nx.community.louvain_communities(H, resolution=resolution, seed=int(rng.integers(2**31)))
    lab = np.zeros(G.n, dtype=np.int64)
    for c, nodes in enumerate(comms):
        lab[list(nodes)] = c
    return lab


class Cluster:
    """Cluster partition + cluster-level design quantities (exact exposure sd, within-cluster share)."""

    def __init__(self, G: Graph, lab: np.ndarray):
        self.G, self.lab = G, lab
        _, self.lab = np.unique(lab, return_inverse=True)
        self.k = int(self.lab.max()) + 1
        self.P = sp.csr_matrix((np.ones(G.n), (np.arange(G.n), self.lab)), shape=(G.n, self.k))

    def assign(self, p: float, rng) -> np.ndarray:
        zc = (rng.random(self.k) < p).astype(float)
        return self.P @ zc

    @property
    def M(self):
        """M[i,c] = number of neighbours of i in cluster c."""
        if not hasattr(self, "_M"):
            self._M = (self.G.A @ self.P).tocsr()
        return self._M

    def rho(self) -> float:
        """share of neighbour pairs (i,j) that are in the same cluster."""
        A = self.G.A.tocoo()
        return float((self.lab[A.row] == self.lab[A.col]).mean())

    def exposure_sd(self, p: float) -> np.ndarray:
        """exact design sd of g1_i under cluster randomisation: sqrt(p(1-p) sum_c (m_ic/d_i)^2)."""
        d = self.G.deg
        Mi = self.M.multiply(1.0 / d[:, None]).tocsr()
        return np.sqrt(p * (1 - p) * np.asarray(Mi.multiply(Mi).sum(1)).ravel())

    def n_touched(self) -> np.ndarray:
        """number of distinct clusters touched by the closed neighbourhood of i."""
        C = (self.M + self.P).tocsr()
        C.data[:] = 1
        return np.asarray(C.sum(1)).ravel()


class MixSampler:
    """H9 mixed-saturation design (cf. randomized saturation designs): each cluster c draws a saturation s_c uniformly from
    `levels` (per assignment), then every unit of c is treated independently with probability s_c.  A partition into singletons
    is the unit-level version (then z is marginally Bernoulli(mean(levels)) and the design is that of Bernoulli).  The last draw
    of the unit's own saturation is kept in `last_p` (used by the 'own saturation' regression variants)."""

    def __init__(self, G: Graph, lab: np.ndarray, levels):
        self.C = Cluster(G, lab)
        self.levels = np.asarray(levels, dtype=float)
        self.last_p = None

    def __call__(self, rng):
        s = self.levels[rng.integers(0, len(self.levels), self.C.k)]
        pi = self.C.P @ s
        self.last_p = pi
        return (rng.random(self.C.G.n) < pi).astype(float)

    def exposure_sd(self) -> np.ndarray:
        """exact design sd of g1_i: Var(sum of z over the m_ic neighbours in c) = m E[s(1-s)] + m^2 Var(s), clusters independent."""
        mu, es2 = self.levels.mean(), (self.levels ** 2).mean()
        M = self.C.M
        d = self.C.G.deg
        M2 = M.multiply(M)
        v = np.asarray(M.sum(1)).ravel() * (mu - es2) + np.asarray(M2.sum(1)).ravel() * (es2 - mu ** 2)
        return np.sqrt(np.maximum(v, 0)) / d


def dependence_kernel(G: Graph, C: Cluster):
    """0/1 kernel: i ~ j iff the clusters touched by N[i] and by N[j] intersect (their assignments share a cluster draw);
    for singleton clusters this is the distance-<=2 kernel K2.  Returned dense float32 when it is not sparse."""
    T = ((G.A + sp.identity(G.n, format="csr")) @ C.P).tocsr()
    T.data[:] = 1.0
    K = (T @ T.T).tocsr()
    K.data[:] = 1.0
    if K.nnz > 0.08 * G.n ** 2:
        return K.toarray().astype(np.float32)
    return K


def bernoulli_exposure_sd(G: Graph, p: float) -> np.ndarray:
    return np.sqrt(p * (1 - p) / G.deg)

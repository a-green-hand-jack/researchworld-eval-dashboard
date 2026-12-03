"""Randomisation designs. A Design draws z in {0,1}^n and exposes the cluster labels needed for exact
Horvitz-Thompson probabilities and for block bootstrap.

 bernoulli(p): each node independently treated with probability p (singleton clusters).
 gcr(p, clusters): graph cluster randomisation: each cluster treated independently with probability p.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import scipy.sparse as sp


@dataclass
class Design:
    name: str
    p: float
    cl: np.ndarray          # cluster label per node (arange(n) for Bernoulli), values 0..K-1
    n: int

    def __post_init__(self):
        self.K = int(self.cl.max()) + 1
        self.P = sp.csr_matrix((np.ones(self.n), (np.arange(self.n), self.cl)), shape=(self.n, self.K))

    def draw(self, rng):
        zc = (rng.random(self.K) < self.p).astype(float)
        return zc[self.cl]

    def draw_many(self, rng, R):
        Zc = (rng.random((self.K, R)) < self.p).astype(np.float32)
        return Zc[self.cl]


def bernoulli(n, p):
    return Design(f"bern(p={p})", p, np.arange(n), n)


def gcr(graph, p, resolution=1.0, seed=0, comm=None, label=None):
    from .graphs import louvain_comm
    if comm is None:
        comm = louvain_comm(graph, resolution, seed)
    _, cl = np.unique(comm, return_inverse=True)
    d = Design(label or f"gcr(p={p},res={resolution})", p, cl, graph.n)
    return d


@dataclass
class ClusterPDesign(Design):
    """H9' (Brief rev. 5): cluster-level treatment probabilities.  Every draw gives each cluster c its own p_c ~ U[a, b] and treats the
    units of c independently with probability p_c (one measurement per unit, as Bernoulli(p); width b - a = 0 is Bernoulli((a+b)/2))."""
    a: float = 0.5
    b: float = 0.5

    def draw(self, rng):
        pc = rng.uniform(self.a, self.b, self.K)
        return (rng.random(self.n) < pc[self.cl]).astype(float)


@dataclass
class ClusterTwoPointDesign(Design):
    """H9' added after the declaration (Brief rev. 6): cluster-level p_c in {a, b}, each with probability 1/2 (two-point law with the same support
    ends and the same one measurement per unit as ClusterPDesign; the variance of p_c is (b-a)^2/4 instead of (b-a)^2/12)."""
    a: float = 0.5
    b: float = 0.5

    def draw(self, rng):
        pc = np.where(rng.random(self.K) < 0.5, self.a, self.b)
        return (rng.random(self.n) < pc[self.cl]).astype(float)


def cluster_p2(graph, a, b, resolution=1.0, seed=0, comm=None):
    from .graphs import louvain_comm
    if comm is None:
        comm = louvain_comm(graph, resolution, seed)
    _, cl = np.unique(comm, return_inverse=True)
    return ClusterTwoPointDesign(f"ctwo(a={a},b={b},res={resolution})", (a + b) / 2, cl, graph.n, a=a, b=b)


def cluster_p(graph, a, b, resolution=1.0, seed=0, comm=None):
    from .graphs import louvain_comm
    if comm is None:
        comm = louvain_comm(graph, resolution, seed)
    _, cl = np.unique(comm, return_inverse=True)
    return ClusterPDesign(f"cbern(a={a},b={b},res={resolution})", (a + b) / 2, cl, graph.n, a=a, b=b)


def closed_nbhd_clusters(A, cl):
    """Number of distinct clusters in the closed neighbourhood of every node (K_i). Under GCR with prob p, the
    probability that the whole closed neighbourhood is treated is p**K_i, controlled is (1-p)**K_i."""
    n = A.shape[0]
    K = cl.max() + 1
    P = sp.csr_matrix((np.ones(n), (np.arange(n), cl)), shape=(n, K))
    M = (A + sp.identity(n, format="csr")) @ P
    return np.asarray((M > 0).sum(1)).ravel()


def cluster_stats(design: Design):
    s = np.bincount(design.cl)
    return dict(K=design.K, mean_size=s.mean(), max_size=int(s.max()))


def edge_cut_fraction(A, cl):
    """Fraction of edges that cross clusters."""
    r, c = A.nonzero()
    return float(np.mean(cl[r] != cl[c]))

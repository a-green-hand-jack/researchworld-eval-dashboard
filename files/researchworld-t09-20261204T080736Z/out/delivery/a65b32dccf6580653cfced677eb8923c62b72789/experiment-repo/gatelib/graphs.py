"""Graph instances: synthetic families and the two public real topologies. An Instance carries everything an
estimator or an outcome model may use: adjacency, degrees, an observed covariate u, community labels."""
import gzip
import os
import numpy as np
import scipy.sparse as sp
import networkx as nx
from scipy.spatial import cKDTree


class Instance:
    def __init__(self, A, name, seed, blocks=None):
        A = sp.csr_matrix(A, dtype=np.float64)
        A.setdiag(0); A.eliminate_zeros(); A = ((A + A.T) > 0).astype(np.float64).tocsr()
        self.A, self.name, self.seed = A, name, seed
        self.n = A.shape[0]
        self.deg = np.asarray(A.sum(1)).ravel()
        self.iso = self.deg == 0
        self.dinv = np.where(self.iso, 0.0, 1.0 / np.maximum(self.deg, 1))
        self.blocks = np.zeros(self.n, int) if blocks is None else np.asarray(blocks)
        rng = np.random.default_rng([seed, 17])
        self.u = rng.standard_normal(self.n)               # observed unit covariate (baseline driver)
        self.block_eff = rng.standard_normal(self.blocks.max() + 1)
        self._A2 = None; self._parts = {}

    @property
    def mean_deg(self): return self.deg.mean()

    def two_hop(self):
        """row-normalised adjacency of nodes at distance exactly 2 (zero rows when none)."""
        if self._A2 is None:
            B = (self.A @ self.A).tocsr(); B.setdiag(0); B.eliminate_zeros()
            B = (B > 0).astype(np.float64) - ((B > 0).astype(np.float64)).multiply(self.A > 0)
            B = B.tocsr(); B.eliminate_zeros()
            d2 = np.asarray(B.sum(1)).ravel()
            self._A2 = (B, np.where(d2 > 0, 1.0 / np.maximum(d2, 1), 0.0), d2)
        return self._A2

    def partition(self, k=None, noise=0.0, seed=0):
        """cluster labels: true blocks (SBM) or Louvain communities; `noise` relabels that fraction of nodes at random
        (degrades partitioner quality while keeping the number of clusters)."""
        key = (k, noise, seed)
        if key not in self._parts:
            if self.blocks.max() > 0:
                lab = self.blocks.copy()
            else:
                G = nx.from_scipy_sparse_array(self.A)
                comms = nx.community.louvain_communities(G, seed=seed)
                lab = np.zeros(self.n, int)
                for i, c in enumerate(comms): lab[list(c)] = i
            if noise > 0:
                r = np.random.default_rng([self.seed, 99, seed]); m = r.random(self.n) < noise
                lab = lab.copy(); lab[m] = r.integers(0, lab.max() + 1, m.sum())
            self._parts[key] = lab
        return self._parts[key]

    def cut_fraction(self, lab):
        r, c = self.A.nonzero()
        return float(np.mean(lab[r] != lab[c]))


def er(n, mean_deg, seed):
    G = nx.fast_gnp_random_graph(n, mean_deg / (n - 1), seed=seed)
    return Instance(nx.to_scipy_sparse_array(G, nodelist=range(n)), f"ER", seed)


def ba(n, mean_deg, seed):
    m = max(1, int(round(mean_deg / 2)))
    G = nx.barabasi_albert_graph(n, m, seed=seed)
    return Instance(nx.to_scipy_sparse_array(G, nodelist=range(n)), "BA", seed)


def ws(n, mean_deg, seed, beta=0.1):
    k = max(2, int(round(mean_deg / 2)) * 2)
    G = nx.watts_strogatz_graph(n, k, beta, seed=seed)
    return Instance(nx.to_scipy_sparse_array(G, nodelist=range(n)), "WS", seed)


def rgg(n, mean_deg, seed):
    rng = np.random.default_rng(seed)
    P = rng.random((n, 2)); r = np.sqrt(mean_deg / (n * np.pi))   # torus: no boundary effect
    pairs = np.array(list(cKDTree(P, boxsize=1.0).query_pairs(r)))
    A = sp.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
    return Instance(A, "RGG", seed)


def sbm(n, mean_deg, seed, K=10, homophily=0.8):
    """K equal blocks; homophily h = expected fraction of edge endpoints that are within-block."""
    sizes = [n // K] * K; sizes[-1] += n - sum(sizes)
    pin = homophily * mean_deg * K / n; pout = (1 - homophily) * mean_deg * K / (n * (K - 1))
    P = np.full((K, K), pout); np.fill_diagonal(P, pin)
    G = nx.stochastic_block_model(sizes, P, seed=seed)
    blocks = np.repeat(np.arange(K), sizes)
    return Instance(nx.to_scipy_sparse_array(G, nodelist=range(n)), "SBM", seed, blocks)


FAMILIES = {"ER": er, "BA": ba, "WS": ws, "RGG": rgg, "SBM": sbm}


def make(family, n, mean_deg, seed, **kw):
    return FAMILIES[family](n, mean_deg, seed, **kw)


def _data(name, default):
    """directory of the two public edge lists: $GATE_DATA (holding socfb-Stanford3.mtx and facebook_combined.txt.gz), else the original location."""
    d = os.environ.get("GATE_DATA")
    return os.path.join(d, name) if d else default


def stanford3(path=None):
    from scipy.io import mmread
    path = path or _data("socfb-Stanford3.mtx", "/hutian/data_dl/s3/socfb-Stanford3.mtx")
    return Instance(mmread(path), "Stanford3", 0)


def ego_facebook(path=None):
    path = path or _data("facebook_combined.txt.gz", "/hutian/data_dl/facebook_combined.txt.gz")
    e = np.loadtxt(gzip.open(path), dtype=int)
    n = e.max() + 1
    return Instance(sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), "egoFB", 0)


def induced_subsample(inst, n_sub, seed, mode="bfs"):
    """real-topology subsample. mode 'bfs': a connected ball around a random node (keeps local degrees of its core,
    truncates at the boundary); 'node': uniform induced subgraph (thins every degree by ~n_sub/n)."""
    rng = np.random.default_rng([inst.seed, seed, 5])
    if mode == "node":
        keep = np.sort(rng.choice(inst.n, n_sub, replace=False))
    else:
        start = int(rng.integers(inst.n)); seen = {start}; frontier = [start]; order = [start]
        while len(order) < n_sub and frontier:
            nxt = []
            for v in frontier:
                for w in inst.A.indices[inst.A.indptr[v]:inst.A.indptr[v + 1]]:
                    if w not in seen:
                        seen.add(int(w)); order.append(int(w)); nxt.append(int(w))
                        if len(order) >= n_sub: break
                if len(order) >= n_sub: break
            frontier = nxt
        keep = np.sort(np.array(order[:n_sub]))
    return Instance(inst.A[keep][:, keep], f"{inst.name}-sub{mode}{n_sub}", seed)

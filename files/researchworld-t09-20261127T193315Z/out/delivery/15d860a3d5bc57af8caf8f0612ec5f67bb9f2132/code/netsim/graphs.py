"""Graph generators and the Graph container (sparse adjacency + cached operators).

All graphs are undirected, unweighted, simple; synthetic ones are reduced to their largest
connected component so every unit has at least one neighbour.
"""
from __future__ import annotations

import gzip
import os
from dataclasses import dataclass, field

import networkx as nx
import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

DATA_DIR = os.environ.get("NETSIM_DATA", "/hutian/data")


class _TwoHop:
    """(W2 z)_i = [sum_{j~i} sum_{k~j, k!=i} z_k] / [sum_{j~i} (d_j - 1)] = (A(Az) - deg*z) / (A deg - deg)."""

    def __init__(self, A, deg, inv):
        self.A, self.deg, self.inv = A, deg, inv

    def __matmul__(self, z):
        return self.inv * (self.A @ (self.A @ z) - self.deg * z)


@dataclass
class Graph:
    A: sp.csr_matrix
    name: str = ""
    blocks: np.ndarray | None = None          # planted community labels (SBM) if any
    meta: dict = field(default_factory=dict)
    _cache: dict = field(default_factory=dict, repr=False)

    @property
    def n(self) -> int:
        return self.A.shape[0]

    @property
    def deg(self) -> np.ndarray:
        if "deg" not in self._cache:
            self._cache["deg"] = np.asarray(self.A.sum(1)).ravel()
        return self._cache["deg"]

    @property
    def W(self) -> sp.csr_matrix:
        """Row-normalised adjacency: (W z)_i = fraction of i's neighbours treated."""
        if "W" not in self._cache:
            inv = 1.0 / np.maximum(self.deg, 1)
            self._cache["W"] = sp.diags(inv) @ self.A
        return self._cache["W"]

    @property
    def W2(self) -> sp.csr_matrix:
        """Row-normalised two-walk matrix with the diagonal removed (2-hop exposure)."""
        if "W2" not in self._cache:
            B = (self.A @ self.A).tocsr()
            B = (B - sp.diags(B.diagonal())).tocsr()       # remove the diagonal without a LIL round trip (memory)
            B.eliminate_zeros()
            r = np.asarray(B.sum(1)).ravel()
            self._cache["W2"] = sp.diags(1.0 / np.maximum(r, 1)) @ B
        return self._cache["W2"]

    @property
    def W2op(self):
        """Matrix-free W2 (same operator as `W2`, no n x n product is formed: usable on the large real graphs)."""
        if "W2op" not in self._cache:
            A, d = self.A, self.deg
            inv = 1.0 / np.maximum(A @ d - d, 1)
            self._cache["W2op"] = _TwoHop(A, d, inv)
        return self._cache["W2op"]

    @property
    def K2(self) -> sp.csr_matrix:
        """0/1 dependence kernel: i~j iff graph distance <= 2 (incl. i=j)."""
        if "K2" not in self._cache:
            K = (self.A @ self.A + self.A + sp.identity(self.n, format="csr")).tocsr()
            K.data[:] = 1.0
            self._cache["K2"] = K
        return self._cache["K2"]

    @property
    def K4(self):
        """dense float32 0/1 kernel: i~j iff graph distance <= 4 (the reach of features that use the 2-hop exposure)."""
        if "K4" not in self._cache:
            B = (self.A @ self.A + self.A + sp.identity(self.n, format="csr")).toarray().astype(np.float32)
            B = (B > 0).astype(np.float32)
            self._cache["K4"] = ((B @ B) > 0).astype(np.float32)
        return self._cache["K4"]

    def stats(self) -> dict:
        d = self.deg
        return dict(n=self.n, m=int(d.sum() / 2), dbar=float(d.mean()), dmin=int(d.min()),
                    dmax=int(d.max()), dharm=float(1.0 / np.mean(1.0 / d)), dcv=float(d.std() / d.mean()))


def _lcc(A: sp.csr_matrix, blocks=None):
    nc, lab = connected_components(A, directed=False)
    if nc > 1:
        big = np.argmax(np.bincount(lab))
        keep = np.where(lab == big)[0]
        A = A[keep][:, keep]
        if blocks is not None:
            blocks = blocks[keep]
    return A.tocsr(), blocks


def _from_pairs(n, i, j):
    m = i != j
    i, j = i[m], j[m]
    lo, hi = np.minimum(i, j), np.maximum(i, j)
    key = np.unique(lo.astype(np.int64) * n + hi)
    lo, hi = key // n, key % n
    A = sp.coo_matrix((np.ones(2 * len(lo)), (np.r_[lo, hi], np.r_[hi, lo])), shape=(n, n)).tocsr()
    return A


def er(n: int, d: float, rng) -> Graph:
    m = int(round(n * d / 2 * 1.002))
    i = rng.integers(0, n, m)
    j = rng.integers(0, n, m)
    A, _ = _lcc(_from_pairs(n, i, j))
    return Graph(A, f"ER(d={d})")


def sbm(n: int, d: float, k: int, rho: float, rng) -> Graph:
    """k equal blocks; a share rho of edge endpoints are within-block (rho=1/k: no community structure)."""
    blocks = np.repeat(np.arange(k), int(np.ceil(n / k)))[:n]
    m = int(round(n * d / 2 * 1.002))
    m_in = int(round(rho * m))
    # within-block edges: choose a block proportional to size, then two nodes inside it
    order = [np.where(blocks == b)[0] for b in range(k)]
    sizes = np.array([len(o) for o in order])
    bsel = rng.choice(k, size=m_in, p=sizes / sizes.sum())
    ii, jj = np.empty(m_in, dtype=np.int64), np.empty(m_in, dtype=np.int64)
    for b in range(k):
        s = np.where(bsel == b)[0]
        ii[s] = order[b][rng.integers(0, sizes[b], len(s))]
        jj[s] = order[b][rng.integers(0, sizes[b], len(s))]
    # between-block edges: uniform pairs, reject same block
    m_out = m - m_in
    a = rng.integers(0, n, 3 * m_out + 10)
    b_ = rng.integers(0, n, 3 * m_out + 10)
    ok = blocks[a] != blocks[b_]
    a, b_ = a[ok][:m_out], b_[ok][:m_out]
    A = _from_pairs(n, np.r_[ii, a], np.r_[jj, b_])
    A, bl = _lcc(A, blocks)
    return Graph(A, f"SBM(d={d},k={k},rho={rho})", blocks=bl)


def ba(n: int, m: int, rng) -> Graph:
    G = nx.barabasi_albert_graph(n, m, seed=int(rng.integers(2**31)))
    A, _ = _lcc(nx.to_scipy_sparse_array(G, format="csr", dtype=float).tocsr())
    return Graph(A, f"BA(m={m})")


def ws(n: int, k: int, beta: float, rng) -> Graph:
    G = nx.watts_strogatz_graph(n, k, beta, seed=int(rng.integers(2**31)))
    A, _ = _lcc(nx.to_scipy_sparse_array(G, format="csr", dtype=float).tocsr())
    return Graph(A, f"WS(k={k},beta={beta})")


def load_stanford3() -> Graph:
    import zipfile
    path = os.path.join(DATA_DIR, "socfb-Stanford3.zip")
    with zipfile.ZipFile(path) as z, z.open("socfb-Stanford3.mtx") as f:
        lines = [l for l in f.read().decode().splitlines() if l and not l.startswith("%")]
    n = int(lines[0].split()[0])
    e = np.array([l.split()[:2] for l in lines[1:]], dtype=np.int64) - 1
    A, _ = _lcc(_from_pairs(n, e[:, 0], e[:, 1]))
    return Graph(A, "Stanford3")


def load_egofb() -> Graph:
    with gzip.open(os.path.join(DATA_DIR, "facebook_combined.txt.gz"), "rt") as f:
        e = np.array([l.split() for l in f if l.strip()], dtype=np.int64)
    n = int(e.max()) + 1
    A, _ = _lcc(_from_pairs(n, e[:, 0], e[:, 1]))
    return Graph(A, "ego-Facebook")


def make_graph(spec: dict, rng) -> Graph:
    """spec: {'kind': 'er'|'sbm'|'ba'|'ws'|'stanford3'|'egofb', ...params}"""
    kind = spec["kind"]
    if kind == "er":
        return er(spec["n"], spec["d"], rng)
    if kind == "sbm":
        return sbm(spec["n"], spec["d"], spec.get("k", 10), spec.get("rho", 0.7), rng)
    if kind == "ba":
        return ba(spec["n"], spec["m"], rng)
    if kind == "ws":
        return ws(spec["n"], spec["k"], spec.get("beta", 0.1), rng)
    if kind == "stanford3":
        return load_stanford3()
    if kind == "egofb":
        return load_egofb()
    raise ValueError(kind)

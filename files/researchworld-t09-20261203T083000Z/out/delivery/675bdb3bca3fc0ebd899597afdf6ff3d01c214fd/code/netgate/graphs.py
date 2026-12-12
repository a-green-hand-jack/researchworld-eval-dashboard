"""Graph generation and loading. All graphs: undirected, unweighted, no self loops, largest connected component."""
from dataclasses import dataclass
import os
import numpy as np
import scipy.sparse as sp
import scipy.sparse.csgraph as csg
import networkx as nx

DATA_DIR = os.environ.get("NETGATE_DATA", os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "data"))


@dataclass
class GraphData:
    name: str
    A: sp.csr_matrix          # symmetric binary adjacency
    deg: np.ndarray
    W: sp.csr_matrix          # row-normalised adjacency D^-1 A
    blocks: np.ndarray        # planted blocks if any, else Louvain labels
    louvain: np.ndarray       # Louvain communities (analyst-computed clusters)
    n: int


def _lcc(A):
    A = sp.csr_matrix(A)
    A = ((A + A.T) > 0).astype(np.float64)
    A.setdiag(0)
    A.eliminate_zeros()
    nc, lab = csg.connected_components(A, directed=False)
    big = np.argmax(np.bincount(lab))
    keep = np.where(lab == big)[0]
    return sp.csr_matrix(A[keep][:, keep]), keep


def _louvain(A, seed, resolution=1.0):
    G = nx.from_scipy_sparse_array(A)
    comms = nx.community.louvain_communities(G, seed=seed, resolution=resolution)
    lab = np.zeros(A.shape[0], dtype=np.int64)
    for k, c in enumerate(comms):
        lab[list(c)] = k
    return lab


def louvain_labels(g: GraphData, resolution: float, seed: int = 0):
    return _louvain(g.A, seed, resolution)


def make_synthetic(kind, n, deg, seed, **kw):
    """Return (adjacency, planted blocks or None). `deg` is the target mean degree."""
    rng = np.random.default_rng(seed)
    blocks = None
    if kind == "er":
        G = nx.fast_gnp_random_graph(n, deg / (n - 1), seed=seed)
    elif kind == "ba":
        G = nx.barabasi_albert_graph(n, max(1, int(round(deg / 2))), seed=seed)
    elif kind == "ws":
        k = int(round(deg / 2)) * 2
        G = nx.watts_strogatz_graph(n, k, kw.get("beta", 0.1), seed=seed)
    elif kind == "sbm":
        K = kw.get("K", 10)
        mix = kw.get("mix", 0.1)        # fraction of a node's edges leaving its block (expected)
        sizes = [n // K] * K
        sizes[-1] += n - sum(sizes)
        m = n // K
        p_in = deg * (1 - mix) / (m - 1)
        p_out = deg * mix / (n - m)
        P = np.full((K, K), p_out)
        np.fill_diagonal(P, p_in)
        G = nx.stochastic_block_model(sizes, P, seed=seed)
        blocks = np.repeat(np.arange(K), sizes)
    elif kind == "rgg":
        r = np.sqrt(deg / (np.pi * n))
        G = nx.random_geometric_graph(n, r, seed=seed)
    else:
        raise ValueError(kind)
    A = nx.to_scipy_sparse_array(G, format="csr", dtype=np.float64)
    return sp.csr_matrix(A), blocks


def load_real(name):
    if name == "stanford3":
        path = os.path.join(DATA_DIR, "socfb-Stanford3.mtx")
        import scipy.io
        A = scipy.io.mmread(path).tocsr()
    elif name == "egofb":
        path = os.path.join(DATA_DIR, "facebook_combined.txt")
        e = np.loadtxt(path, dtype=np.int64)
        n = e.max() + 1
        A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    else:
        raise ValueError(name)
    return A


def build(kind, n=2000, deg=10, seed=0, louvain_res=1.0, **kw) -> GraphData:
    if kind in ("stanford3", "egofb"):
        A0 = load_real(kind)
        A, _ = _lcc(A0)
        blocks = None
        name = kind
    else:
        A0, blocks = make_synthetic(kind, n, deg, seed, **kw)
        A, keep = _lcc(A0)
        if blocks is not None:
            blocks = blocks[keep]
        name = kind
    d = np.asarray(A.sum(1)).ravel()
    W = sp.diags(1.0 / d) @ A
    lv = _louvain(A, seed, louvain_res)
    if blocks is None:
        blocks = lv
    return GraphData(name, A, d, sp.csr_matrix(W), blocks, lv, A.shape[0])


def perturb(g: GraphData, drop: float, add: float, seed: int):
    """Analyst's graph with a fraction `drop` of true edges removed and `add`*m spurious random edges added."""
    rng = np.random.default_rng(seed)
    U = sp.triu(g.A, 1).tocoo()
    m = len(U.row)
    keep = rng.random(m) >= drop
    r, c = list(U.row[keep]), list(U.col[keep])
    na = int(round(add * m))
    if na > 0:
        rr = rng.integers(0, g.n, na)
        cc = rng.integers(0, g.n, na)
        ok = rr != cc
        r += list(rr[ok]); c += list(cc[ok])
    B = sp.coo_matrix((np.ones(len(r)), (r, c)), shape=(g.n, g.n)).tocsr()
    B = ((B + B.T) > 0).astype(np.float64)
    d = np.asarray(B.sum(1)).ravel()
    dinv = np.where(d > 0, 1.0 / np.maximum(d, 1), 0.0)
    W = sp.csr_matrix(sp.diags(dinv) @ B)
    return GraphData(g.name + "_noisy", sp.csr_matrix(B), d, W, g.blocks, g.louvain, g.n)

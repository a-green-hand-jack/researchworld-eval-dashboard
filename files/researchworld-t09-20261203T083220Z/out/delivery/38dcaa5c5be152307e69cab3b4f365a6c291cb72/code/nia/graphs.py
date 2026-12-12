"""Graph construction: synthetic families and two public Facebook graphs.

All graphs are returned as symmetric binary scipy CSR matrices restricted to the
largest connected component (so every unit has >=1 neighbour and rho_i is defined).
"""
import gzip
import hashlib
import io
import os
import zipfile

import networkx as nx
import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

DATA_DIR = os.environ.get("NIA_DATA", os.path.join(os.path.dirname(__file__), "..", "..", "data"))

SOURCES = {
    "stanford3": dict(
        url="https://nrvis.com/download/data/socfb/socfb-Stanford3.zip",
        file="socfb-Stanford3.zip",
        sha256="b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d",
    ),
    "egofb": dict(
        url="https://snap.stanford.edu/data/facebook_combined.txt.gz",
        file="facebook_combined.txt.gz",
        sha256="125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7",
    ),
}


def fetch(name):
    """Download a public graph into DATA_DIR (idempotent) and verify its SHA-256."""
    import urllib.request
    s = SOURCES[name]
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, s["file"])
    if not os.path.exists(path):
        urllib.request.urlretrieve(s["url"], path)
    h = hashlib.sha256(open(path, "rb").read()).hexdigest()
    if h != s["sha256"]:
        raise RuntimeError(f"{name}: sha256 mismatch {h}")
    return path


def _lcc(A):
    A = sp.csr_matrix(A)
    A.setdiag(0)
    A.eliminate_zeros()
    A.data[:] = 1.0
    nc, lab = connected_components(A, directed=False)
    keep = np.flatnonzero(lab == np.bincount(lab).argmax())
    A = A[keep][:, keep].tocsr()
    return A


def _from_nx(G):
    return _lcc(nx.to_scipy_sparse_array(G, format="csr", dtype=float))


def _read_mtx_zip(path):
    with zipfile.ZipFile(path) as z:
        name = [n for n in z.namelist() if n.endswith(".mtx")][0]
        txt = z.read(name).decode()
    lines = [l for l in txt.splitlines() if l and not l.startswith("%")]
    n, _, m = map(int, lines[0].split())
    e = np.loadtxt(io.StringIO("\n".join(lines[1:])), dtype=np.int64) - 1
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n))
    return _lcc(A + A.T)


def _read_edgelist_gz(path):
    with gzip.open(path, "rt") as f:
        e = np.loadtxt(f, dtype=np.int64)
    n = e.max() + 1
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n))
    return _lcc(A + A.T)


def make_graph(kind, n=4000, deg=10, seed=0, **kw):
    """kind in er, sbm, ba, ws, stanford3, egofb. `deg` is the target mean degree."""
    if kind == "stanford3":
        return _read_mtx_zip(fetch("stanford3"))
    if kind == "egofb":
        return _read_edgelist_gz(fetch("egofb"))
    if kind == "er":
        return _from_nx(nx.fast_gnp_random_graph(n, deg / (n - 1), seed=seed))
    if kind == "ba":
        return _from_nx(nx.barabasi_albert_graph(n, max(1, int(round(deg / 2))), seed=seed))
    if kind == "ws":
        k = int(round(deg / 2)) * 2
        return _from_nx(nx.watts_strogatz_graph(n, k, kw.get("beta", 0.1), seed=seed))
    if kind == "sbm":
        nb = kw.get("blocks", max(2, n // 100))
        sizes = [n // nb] * nb
        frac_in = kw.get("frac_in", 0.7)
        pin = deg * frac_in / (sizes[0] - 1)
        pout = deg * (1 - frac_in) / (n - sizes[0])
        P = np.full((nb, nb), pout)
        np.fill_diagonal(P, pin)
        return _from_nx(nx.stochastic_block_model(sizes, P.tolist(), seed=seed, sparse=True))
    raise ValueError(kind)


def graph_stats(A):
    d = np.asarray(A.sum(1)).ravel()
    return dict(n=A.shape[0], edges=int(A.nnz // 2), mean_deg=d.mean(), harm_deg=len(d) / (1 / d).sum(),
                max_deg=int(d.max()), min_deg=int(d.min()))


def perturb_edges(A, drop=0.0, add=0.0, seed=0):
    """Observed-graph model: drop each undirected edge w.p. `drop`, add `add`*|E| uniformly random edges.

    Units left without any edge keep one randomly chosen original edge (so exposure stays defined).
    """
    rng = np.random.default_rng([seed, 31337])
    U = sp.triu(A, k=1).tocoo()
    r, c = U.row, U.col
    keep = rng.random(len(r)) >= drop
    kr, kc = r[keep], c[keep]
    m_add = int(round(add * len(r)))
    n = A.shape[0]
    ar, ac = rng.integers(0, n, m_add), rng.integers(0, n, m_add)
    ok = ar != ac
    rows = np.concatenate([kr, ar[ok]])
    cols = np.concatenate([kc, ac[ok]])
    B = sp.coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
    B = sp.csr_matrix(B + B.T)
    B.data[:] = 1.0
    deg = np.asarray(B.sum(1)).ravel()
    iso = np.flatnonzero(deg == 0)
    if len(iso):
        rr, cc = [], []
        for i in iso:
            nb = A.indices[A.indptr[i]:A.indptr[i + 1]]
            j = rng.choice(nb)
            rr += [i, j]; cc += [j, i]
        B = B + sp.coo_matrix((np.ones(len(rr)), (rr, cc)), shape=(n, n))
        B = sp.csr_matrix(B)
        B.data[:] = 1.0
    return B

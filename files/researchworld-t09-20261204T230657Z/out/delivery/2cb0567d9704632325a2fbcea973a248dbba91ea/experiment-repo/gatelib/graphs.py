"""Graph generators and public-graph loaders. All graphs are returned as a symmetric CSR
adjacency (float64, no self loops) restricted to nodes of degree >= 1 (isolates carry no
exposure and are dropped; the returned n is the effective n)."""
import gzip
import io
import os
import zipfile

import networkx as nx
import numpy as np
import scipy.sparse as sp

DATA = os.path.join(os.path.dirname(__file__), "..", "data")


def _finish(A):
    A = sp.csr_matrix(A, dtype=np.float64)
    A = ((A + A.T) > 0).astype(np.float64)
    A.setdiag(0)
    A.eliminate_zeros()
    deg = np.asarray(A.sum(1)).ravel()
    keep = np.where(deg >= 1)[0]
    if len(keep) < A.shape[0]:
        A = A[keep][:, keep]
    return sp.csr_matrix(A)


def er(n, mean_deg, seed):
    p = mean_deg / (n - 1)
    return _finish(nx.to_scipy_sparse_array(nx.fast_gnp_random_graph(n, p, seed=int(seed))))


def rr(n, d, seed):
    return _finish(nx.to_scipy_sparse_array(nx.random_regular_graph(int(d), n, seed=int(seed))))


def ba(n, mean_deg, seed):
    m = max(1, int(round(mean_deg / 2)))
    return _finish(nx.to_scipy_sparse_array(nx.barabasi_albert_graph(n, m, seed=int(seed))))


def ws(n, mean_deg, seed, beta=0.1):
    k = max(2, 2 * int(round(mean_deg / 2)))
    return _finish(nx.to_scipy_sparse_array(nx.watts_strogatz_graph(n, k, beta, seed=int(seed))))


def sbm(n, mean_deg, seed, blocks=10, ratio=10.0):
    """Planted-partition SBM: within/between connection probability ratio `ratio`, equal blocks,
    expected mean degree `mean_deg`."""
    sizes = [n // blocks] * blocks
    s = n // blocks
    # mean_deg = (s-1) p_in + (n-s) p_out, p_in = ratio*p_out
    p_out = mean_deg / ((s - 1) * ratio + (n - s))
    p_in = ratio * p_out
    P = np.full((blocks, blocks), p_out)
    np.fill_diagonal(P, p_in)
    G = nx.stochastic_block_model(sizes, P.tolist(), seed=int(seed))
    return _finish(nx.to_scipy_sparse_array(G))


def _load_stanford3():
    z = os.path.join(DATA, "socfb-Stanford3.zip")
    with zipfile.ZipFile(z) as zf:
        name = [x for x in zf.namelist() if x.endswith(".mtx")][0]
        txt = zf.read(name).decode()
    rows, cols = [], []
    header_seen = False
    for line in txt.splitlines():
        if line.startswith("%") or not line.strip():
            continue
        a = line.split()
        if not header_seen:
            header_seen = True
            n = int(a[0])
            continue
        rows.append(int(a[0]) - 1)
        cols.append(int(a[1]) - 1)
    A = sp.coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
    return _finish(A)


def _load_egofb():
    with gzip.open(os.path.join(DATA, "facebook_combined.txt.gz"), "rt") as f:
        e = np.loadtxt(io.StringIO(f.read()), dtype=int)
    n = e.max() + 1
    return _finish(sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)))


def stanford3():
    return _load_stanford3()


def egofb():
    return _load_egofb()


def thin_edges(A, keep_frac, seed):
    """Keep each undirected edge independently with prob keep_frac (degree sweep via thinning).
    Isolates are dropped, so effective n shrinks slightly."""
    rng = np.random.default_rng(seed)
    U = sp.triu(A, 1).tocoo()
    m = rng.random(len(U.data)) < keep_frac
    B = sp.coo_matrix((np.ones(m.sum()), (U.row[m], U.col[m])), shape=A.shape)
    return _finish(B + B.T)


def subsample_nodes(A, n_keep, seed):
    """Induced subgraph on a uniformly random node subset of size n_keep (degree sweep at smaller
    n); isolates dropped."""
    rng = np.random.default_rng(seed)
    idx = np.sort(rng.choice(A.shape[0], n_keep, replace=False))
    return _finish(A[idx][:, idx])


def degrees(A):
    return np.asarray(A.sum(1)).ravel()


def make(name, n=None, mean_deg=None, seed=0, **kw):
    if name == "er":
        return er(n, mean_deg, seed)
    if name == "rr":
        return rr(n, mean_deg, seed)
    if name == "ba":
        return ba(n, mean_deg, seed)
    if name == "ws":
        return ws(n, mean_deg, seed, **kw)
    if name == "sbm":
        return sbm(n, mean_deg, seed, **kw)
    if name == "stanford3":
        return stanford3()
    if name == "egofb":
        return egofb()
    raise ValueError(name)

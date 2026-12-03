"""Graph construction. Every graph is reduced to its largest connected component (so no isolated nodes)
and returned as a symmetric 0/1 scipy CSR matrix with a zero diagonal."""
import gzip
import os
import numpy as np
import scipy.sparse as sp
import networkx as nx

DATA_DIR = os.environ.get("GATESIM_DATA", os.path.join(os.path.dirname(__file__), "..", "data_raw"))


def _lcc(A):
    ncomp, lab = sp.csgraph.connected_components(A, directed=False)
    if ncomp > 1:
        keep = np.flatnonzero(lab == np.bincount(lab).argmax())
        A = A[keep][:, keep]
    A = sp.csr_matrix(A)
    A.data[:] = 1.0
    A.setdiag(0)
    A.eliminate_zeros()
    return A


def _from_nx(G):
    return _lcc(nx.to_scipy_sparse_array(G, format="csr", dtype=np.float64))


def make_graph(kind, seed=0, **kw):
    """kind in er, sbm, ba, ws, stanford3, egofb. Returns (A, info dict). Parameters:
    er: n, d (mean degree); sbm: n, d, k (blocks), mu (fraction of edges between blocks);
    ba: n, m; ws: n, k (ring degree), beta."""
    rng = np.random.default_rng(seed)
    info = dict(kind=kind, seed=seed, **kw)
    if kind == "er":
        n, d = kw["n"], kw["d"]
        A = _from_nx(nx.fast_gnp_random_graph(n, d / (n - 1), seed=int(rng.integers(2**31))))
    elif kind == "sbm":
        n, d, k, mu = kw["n"], kw["d"], kw["k"], kw["mu"]
        sizes = [n // k] * k
        sizes[0] += n - sum(sizes)
        m = n // k
        # expected within-block degree (1-mu) d, between-block degree mu d
        pin = (1 - mu) * d / (m - 1)
        pout = mu * d / (n - m)
        P = np.full((k, k), pout)
        np.fill_diagonal(P, pin)
        G = nx.stochastic_block_model(sizes, P.tolist(), seed=int(rng.integers(2**31)))
        info["planted"] = np.repeat(np.arange(k), sizes)
        A = _from_nx(G)
        # keep planted labels aligned with the LCC
        n0 = len(info["planted"])
        ncomp, lab = sp.csgraph.connected_components(sp.csr_matrix(nx.to_scipy_sparse_array(G)), directed=False)
        if ncomp > 1:
            keep = np.flatnonzero(lab == np.bincount(lab).argmax())
            info["planted"] = info["planted"][keep]
    elif kind == "ba":
        A = _from_nx(nx.barabasi_albert_graph(kw["n"], kw["m"], seed=int(rng.integers(2**31))))
    elif kind == "ws":
        A = _from_nx(nx.connected_watts_strogatz_graph(kw["n"], kw["k"], kw["beta"], seed=int(rng.integers(2**31))))
    elif kind == "stanford3":
        A = _read_mtx(os.path.join(DATA_DIR, "socfb-Stanford3.mtx"))
    elif kind == "egofb":
        A = _read_edgelist_gz(os.path.join(DATA_DIR, "facebook_combined.txt.gz"))
    else:
        raise ValueError(kind)
    info["n"] = A.shape[0]
    return A, info


def _read_mtx(path):
    with open(path) as fh:
        for line in fh:
            if not line.startswith("%"):
                n = int(line.split()[0])
                break
        e = np.loadtxt(fh, dtype=np.int64)
    r, c = e[:, 0] - 1, e[:, 1] - 1
    A = sp.coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)).tocsr()
    A = A + A.T
    return _lcc(A)


def _read_edgelist_gz(path):
    with gzip.open(path, "rt") as fh:
        e = np.loadtxt(fh, dtype=np.int64)
    n = int(e.max()) + 1
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    A = A + A.T
    return _lcc(A)


def graph_stats(A):
    deg = np.asarray(A.sum(1)).ravel()
    n = A.shape[0]
    tri = (A @ A).multiply(A).sum() / 6.0
    wedges = (deg * (deg - 1)).sum() / 2.0
    return dict(n=n, edges=int(A.nnz // 2), mean_deg=deg.mean(), harm_deg=1.0 / np.mean(1.0 / deg),
                max_deg=int(deg.max()), min_deg=int(deg.min()), clustering=3 * tri / wedges)


def cluster_graph(A, method, seed=0, k=None, planted=None):
    """Return integer cluster labels (n,). method: louvain, lpa, random (k equal-size random clusters), planted."""
    n = A.shape[0]
    rng = np.random.default_rng(seed)
    if method == "planted":
        return np.asarray(planted)
    if method == "random":
        lab = np.arange(n) % k
        rng.shuffle(lab)
        return lab
    G = nx.from_scipy_sparse_array(A)
    if method == "louvain":
        comms = nx.community.louvain_communities(G, seed=int(rng.integers(2**31)))
    elif method == "lpa":
        comms = list(nx.community.asyn_lpa_communities(G, seed=int(rng.integers(2**31))))
    else:
        raise ValueError(method)
    lab = np.empty(n, dtype=np.int64)
    for i, c in enumerate(comms):
        lab[list(c)] = i
    return lab


def modularity(A, lab):
    G = nx.from_scipy_sparse_array(A)
    comms = [np.flatnonzero(lab == c).tolist() for c in np.unique(lab)]
    return nx.community.modularity(G, comms)

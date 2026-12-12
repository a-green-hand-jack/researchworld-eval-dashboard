"""Graph generators and loaders. Every graph is returned as a Graph(A, name, comm) with A a symmetric
binary scipy CSR matrix on the largest connected component (no isolates), comm an integer community label
(planted for SBM/RGG; Louvain otherwise, used only by designs/outcomes that ask for it)."""
from __future__ import annotations
import gzip, io, os, zipfile
from dataclasses import dataclass
import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

RAW = os.path.join(os.path.dirname(__file__), "..", "..", "data", "raw")


@dataclass
class Graph:
    A: sp.csr_matrix
    name: str
    comm: np.ndarray | None = None

    @property
    def n(self):
        return self.A.shape[0]

    @property
    def deg(self):
        return np.asarray(self.A.sum(1)).ravel()


def _lcc(A, comm=None):
    A = sp.csr_matrix(A)
    A = ((A + A.T) > 0).astype(np.float64)
    A.setdiag(0)
    A.eliminate_zeros()
    k, lab = connected_components(A, directed=False)
    big = np.argmax(np.bincount(lab))
    keep = np.where(lab == big)[0]
    A = A[keep][:, keep].tocsr()
    return A, (None if comm is None else comm[keep])


def _from_edges(r, c, n, name, comm=None):
    A = sp.coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)).tocsr()
    A, comm = _lcc(A, comm)
    return Graph(A, name, comm)


def sbm(n, k, avg_deg, ratio_in_out, rng):
    """Planted-partition SBM, k equal blocks. ratio_in_out = p_in/p_out (1 = Erdos-Renyi, larger = clusterable)."""
    sizes = np.full(k, n // k)
    sizes[: n - sizes.sum()] += 1
    lab = np.repeat(np.arange(k), sizes)
    # solve p_out so the expected degree is avg_deg: d = p_in*(m-1) + p_out*(n-m), p_in = ratio*p_out
    m = n / k
    p_out = avg_deg / (ratio_in_out * (m - 1) + (n - m))
    p_in = ratio_in_out * p_out
    rows, cols = [], []
    # within-block
    start = np.concatenate([[0], np.cumsum(sizes)])
    for b in range(k):
        s = sizes[b]
        ne = rng.binomial(s * (s - 1) // 2, p_in)
        if ne:
            e = _sample_pairs(s, ne, rng) + start[b]
            rows.append(e[0]); cols.append(e[1])
    tot = n * (n - 1) // 2 - int(sum(s * (s - 1) // 2 for s in sizes))
    ne = rng.binomial(tot, p_out)
    # rejection-sample cross-block pairs
    got = 0
    r_all, c_all = [], []
    while got < ne:
        need = int((ne - got) * 1.3) + 10
        i = rng.integers(0, n, need); j = rng.integers(0, n, need)
        ok = (i != j) & (lab[i] != lab[j])
        r_all.append(i[ok]); c_all.append(j[ok]); got += ok.sum()
    if r_all:
        rows.append(np.concatenate(r_all)[:ne]); cols.append(np.concatenate(c_all)[:ne])
    r = np.concatenate(rows); c = np.concatenate(cols)
    return _from_edges(r, c, n, f"sbm(n={n},k={k},d={avg_deg},r={ratio_in_out})", lab)


def _sample_pairs(s, ne, rng):
    i = rng.integers(0, s, int(ne * 1.5) + 10); j = rng.integers(0, s, int(ne * 1.5) + 10)
    ok = i != j
    return np.vstack([i[ok][:ne], j[ok][:ne]]) if ok.sum() >= ne else _sample_pairs(s, ne, rng)


def er(n, avg_deg, rng):
    g = sbm(n, 1, avg_deg, 1.0, rng)
    g.name = f"er(n={n},d={avg_deg})"
    return g


def ba(n, m, rng):
    """Barabasi-Albert preferential attachment (m edges per new node)."""
    import networkx as nx
    G = nx.barabasi_albert_graph(n, m, seed=int(rng.integers(2**31)))
    A = nx.to_scipy_sparse_array(G, format="csr").astype(np.float64)
    A, _ = _lcc(A)
    return Graph(A, f"ba(n={n},m={m})")


def ws(n, k, beta, rng):
    """Watts-Strogatz small-world (ring of degree k, rewiring prob beta)."""
    import networkx as nx
    G = nx.watts_strogatz_graph(n, k, beta, seed=int(rng.integers(2**31)))
    A = nx.to_scipy_sparse_array(G, format="csr").astype(np.float64)
    A, _ = _lcc(A)
    # communities: contiguous ring segments (the natural clusters of a small-world ring)
    comm = (np.arange(A.shape[0]) * 20 // A.shape[0]).astype(int)
    return Graph(A, f"ws(n={n},k={k},b={beta})", comm)


def rgg(n, avg_deg, rng):
    """Random geometric graph on the unit square (strongly clusterable, high clustering coeff.)."""
    from scipy.spatial import cKDTree
    pts = rng.random((n, 2))
    # E[deg] = (n-1) pi r^2  (ignoring boundary)
    r = np.sqrt(avg_deg / (np.pi * (n - 1)))
    pairs = cKDTree(pts).query_pairs(r, output_type="ndarray")
    g = _from_edges(pairs[:, 0], pairs[:, 1], n, f"rgg(n={n},d={avg_deg})")
    return g


def stanford3():
    path = os.path.join(RAW, "stanford", "socfb-Stanford3.zip")
    with zipfile.ZipFile(path) as z:
        nm = [x for x in z.namelist() if x.endswith(".mtx")][0]
        txt = z.read(nm).decode()
    lines = [l for l in txt.splitlines() if l and not l.startswith("%")]
    n = int(lines[0].split()[0])
    e = np.loadtxt(io.StringIO("\n".join(lines[1:])), dtype=np.int64)[:, :2] - 1
    return _from_edges(e[:, 0], e[:, 1], n, "socfb-Stanford3")


def ego_facebook():
    path = os.path.join(RAW, "ego", "facebook_combined.txt.gz")
    with gzip.open(path, "rt") as f:
        e = np.loadtxt(f, dtype=np.int64)
    n = int(e.max()) + 1
    return _from_edges(e[:, 0], e[:, 1], n, "snap-ego-Facebook")


def subsample_bfs(g: Graph, n_target, rng):
    """Connected induced subgraph of ~n_target nodes by BFS from a random seed (used to vary n on real graphs)."""
    from scipy.sparse.csgraph import breadth_first_order
    s = int(rng.integers(g.n))
    order = breadth_first_order(g.A, s, directed=False, return_predecessors=False)
    keep = np.sort(order[:n_target])
    A, _ = _lcc(g.A[keep][:, keep])
    return Graph(A, f"{g.name}|bfs{n_target}")


def make(spec: str, seed: int) -> Graph:
    """Graph from a spec string, e.g. 'sbm:n=3000,k=30,d=20,r=10', 'ba:n=3000,m=10', 'ws:n=3000,k=20,b=0.1',
    'rgg:n=3000,d=20', 'er:n=3000,d=20', 'stanford3', 'ego'."""
    rng = np.random.default_rng(seed)
    kind, _, rest = spec.partition(":")
    kw = dict(x.split("=") for x in rest.split(",")) if rest else {}
    f = lambda k, default=None: float(kw[k]) if k in kw else default
    if kind == "sbm":
        return sbm(int(f("n")), int(f("k")), f("d"), f("r"), rng)
    if kind == "er":
        return er(int(f("n")), f("d"), rng)
    if kind == "ba":
        return ba(int(f("n")), int(f("m")), rng)
    if kind == "ws":
        return ws(int(f("n")), int(f("k")), f("b"), rng)
    if kind == "rgg":
        return rgg(int(f("n")), f("d"), rng)
    if kind in ("stanford3", "ego"):
        g = stanford3() if kind == "stanford3" else ego_facebook()
        if "n" in kw:
            g = subsample_bfs(g, int(f("n")), rng)
        return g
    raise ValueError(spec)


def louvain_comm(g: Graph, resolution=1.0, seed=0):
    """Louvain communities (python-louvain), used for graph cluster randomization."""
    import community as cl
    import networkx as nx
    G = nx.from_scipy_sparse_array(g.A)
    part = cl.best_partition(G, resolution=resolution, random_state=seed)
    return np.array([part[i] for i in range(g.n)])


def perturb(g: Graph, frac: float, rng) -> Graph:
    """Analyst's mis-observed graph: delete a fraction `frac` of the edges uniformly and add as many uniformly random
    non-edges (so the edge count is preserved). Isolated nodes are reattached to one random node."""
    n = g.n
    U = sp.triu(g.A, 1).tocoo()
    m = U.nnz
    k = int(round(frac * m))
    keep = np.ones(m, bool)
    keep[rng.choice(m, k, replace=False)] = False
    r, c = U.row[keep], U.col[keep]
    ra = rng.integers(0, n, k); ca = rng.integers(0, n, k)
    ok = ra != ca
    r = np.concatenate([r, ra[ok]]); c = np.concatenate([c, ca[ok]])
    A = sp.coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)).tocsr()
    A = ((A + A.T) > 0).astype(np.float64)
    iso = np.where(np.asarray(A.sum(1)).ravel() == 0)[0]
    if len(iso):
        j = rng.integers(0, n, len(iso))
        j = np.where(j == iso, (j + 1) % n, j)
        B = sp.coo_matrix((np.ones(len(iso)), (iso, j)), shape=(n, n)).tocsr()
        A = ((A + B + B.T) > 0).astype(np.float64)
    return Graph(A.tocsr(), g.name + f"|obs-rewire{frac}", g.comm)

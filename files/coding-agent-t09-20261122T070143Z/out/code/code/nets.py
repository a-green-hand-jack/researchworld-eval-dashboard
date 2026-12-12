"""Graph construction / loading. All graphs are returned as `Net` (largest connected component, undirected, simple)."""
import os, zlib, gzip
import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components
import networkx as nx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, "results", "cache")
os.makedirs(CACHE, exist_ok=True)


def seed_for(*keys):
    """Stable seed from a tuple of keys (cell, unit, condition, repetition ...)."""
    return np.random.SeedSequence([zlib.crc32(str(k).encode()) for k in keys])


class Net:
    def __init__(self, name, A, comm=None):
        A = sp.csr_matrix(A, dtype=np.float64)
        A.setdiag(0); A.eliminate_zeros()
        A = ((A + A.T) > 0).astype(np.float64).tocsr()
        nc, lab = connected_components(A, directed=False)
        keep = np.flatnonzero(lab == np.argmax(np.bincount(lab)))
        A = A[keep][:, keep].tocsr()
        if comm is not None:
            comm = np.asarray(comm)[keep]
        self.name, self.A, self.n = name, A, A.shape[0]
        self.deg = np.asarray(A.sum(1)).ravel()
        self.dbar = self.deg.mean()
        ld = np.log(self.deg)
        self.ld = (ld - ld.mean()) / (ld.std() + 1e-12)
        self.An = sp.diags(1.0 / self.deg) @ A
        self.An = self.An.tocsr()
        self.comm = comm
        self._K = None

    def set_comm(self, comm):
        _, self.comm = np.unique(comm, return_inverse=True)

    @property
    def K(self):
        """Dependency kernel 1[(I+A)^2 > 0] (float32): units sharing a unit in their closed neighbourhoods."""
        if self._K is None:
            B = (self.A + sp.eye(self.n)).tocsr()
            K = (B @ B).tocsr()
            K.data[:] = 1.0
            self._K = K.astype(np.float32)
        return self._K

    def stats(self):
        A = self.A
        tri = (A @ A).multiply(A).sum() / 6.0
        deg = self.deg
        wedges = (deg * (deg - 1) / 2).sum()
        trans = 3 * tri / wedges if wedges > 0 else 0.0
        c = self.comm
        r, col = A.nonzero()
        cut = float((c[r] != c[col]).mean()) if c is not None else np.nan
        return dict(n=self.n, m=int(A.nnz / 2), dbar=float(self.dbar), dmax=int(deg.max()),
                    mean_inv_deg=float((1 / deg).mean()), transitivity=float(trans),
                    n_comm=int(c.max() + 1) if c is not None else 0, cut_frac=cut)


def louvain_comm(name, A, resolution=1.0, seed=0):
    path = os.path.join(CACHE, f"louvain_{name}_{resolution}_{seed}.npy")
    if os.path.exists(path):
        return np.load(path)
    G = nx.from_scipy_sparse_array(A)
    parts = nx.community.louvain_communities(G, resolution=resolution, seed=seed)
    comm = np.zeros(A.shape[0], dtype=np.int64)
    for k, s in enumerate(parts):
        comm[list(s)] = k
    tmp = path + f".{os.getpid()}.tmp.npy"
    np.save(tmp, comm); os.replace(tmp, path)
    return comm


# ---------- samplers ----------
def _pairs(rng, na, nb, offa, offb, m, same):
    """m random pairs (with replacement) between node ranges; dedup happens in Net()."""
    u = rng.integers(0, na, m) + offa
    v = rng.integers(0, nb, m) + offb
    return u, v


def sbm_edges(rng, sizes, P):
    sizes = np.asarray(sizes); off = np.concatenate([[0], np.cumsum(sizes)])
    us, vs = [], []
    K = len(sizes)
    for a in range(K):
        for b in range(a, K):
            npairs = sizes[a] * (sizes[a] - 1) / 2 if a == b else sizes[a] * sizes[b]
            m = rng.binomial(int(npairs), P[a][b])
            u, v = _pairs(rng, sizes[a], sizes[b], off[a], off[b], m, a == b)
            us.append(u); vs.append(v)
    return np.concatenate(us), np.concatenate(vs)


def make_graph(spec, inst):
    """spec: dict(kind=..., n=..., ...). inst: instance index (graph draw)."""
    kind = spec["kind"]
    name = spec.get("name") or "_".join(f"{k}{v}" for k, v in spec.items())
    if kind in ("stanford3", "egofb"):
        key = ("real", kind)
        A = load_real(kind)
        net = Net(kind, A)
        net.set_comm(louvain_comm(kind, net.A, spec.get("res", 1.0)))
        net.name = name
        return net
    rng = np.random.default_rng(seed_for("graph", name, inst))
    n = spec["n"]; d = spec.get("d", 20)
    comm = None
    if kind == "er":
        u, v = sbm_edges(rng, [n], [[d / (n - 1)]])
    elif kind == "sbm":
        K = spec.get("K", 20); mu = spec.get("mu", 0.1)   # mu = fraction of edges that leave the block
        sizes = np.full(K, n // K); n = sizes.sum()
        pin = d * (1 - mu) / (n // K - 1)
        pout = d * mu / (n - n // K)
        P = np.full((K, K), pout); np.fill_diagonal(P, pin)
        u, v = sbm_edges(rng, sizes, P)
        comm = np.repeat(np.arange(K), n // K)
    elif kind == "ba":
        G = nx.barabasi_albert_graph(n, max(1, int(round(d / 2))), seed=int(rng.integers(2**31)))
        u, v = np.array(G.edges()).T
    elif kind == "ws":
        G = nx.watts_strogatz_graph(n, int(2 * round(d / 2)), spec.get("beta", 0.05), seed=int(rng.integers(2**31)))
        u, v = np.array(G.edges()).T
    elif kind == "plc":   # configuration model with power-law degrees (exponent gamma), mean degree ~ d
        gam = spec.get("gam", 2.5)
        x = (1 - rng.random(n)) ** (-1 / (gam - 1))        # Pareto, xmin=1
        x = x / x.mean() * d
        deg = np.maximum(1, np.round(x)).astype(int)
        deg = np.minimum(deg, int(np.sqrt(n) * 3))
        if deg.sum() % 2: deg[0] += 1
        stubs = np.repeat(np.arange(n), deg); rng.shuffle(stubs)
        u, v = stubs[: len(stubs) // 2], stubs[len(stubs) // 2: 2 * (len(stubs) // 2)]
    else:
        raise ValueError(kind)
    A = sp.coo_matrix((np.ones(len(u)), (u, v)), shape=(n, n))
    net = Net(name, A, comm=comm)
    if comm is None:
        net.set_comm(louvain_comm(f"{name}_{inst}", net.A, spec.get("res", 1.0)))
    else:
        net.set_comm(net.comm)
    return net


def load_real(kind):
    if kind == "stanford3":
        path = os.path.join(DATA, "stanford3", "socfb-Stanford3.mtx")
        import scipy.io
        return scipy.io.mmread(path).tocsr()
    if kind == "egofb":
        path = os.path.join(DATA, "egofb", "facebook_combined.txt.gz")
        e = np.loadtxt(gzip.open(path), dtype=np.int64)
        n = e.max() + 1
        return sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    raise ValueError(kind)


def perturb(net, kind, q, seed):
    """Analyst's observed graph: drop a fraction q of edges ('missing'), add q*m random edges ('spurious'),
    or rewire (drop q*m and add q*m random edges, 'rewire')."""
    rng = np.random.default_rng(seed)
    A = sp.triu(net.A, 1).tocoo()
    m = len(A.row)
    u, v = A.row, A.col
    if kind in ("missing", "rewire"):
        keep = rng.random(m) >= q
        u, v = u[keep], v[keep]
    if kind in ("spurious", "rewire"):
        k = int(q * m)
        uu = rng.integers(0, net.n, k); vv = rng.integers(0, net.n, k)
        u = np.concatenate([u, uu]); v = np.concatenate([v, vv])
    n = net.n
    B = sp.coo_matrix((np.ones(len(u)), (u, v)), shape=(n, n)).tocsr()
    B = ((B + B.T) > 0).astype(np.float64)
    B.setdiag(0); B.eliminate_zeros()
    deg = np.asarray(B.sum(1)).ravel()
    iso = deg == 0
    if iso.any():   # attach isolated nodes to a uniformly random node so features are defined
        idx = np.flatnonzero(iso)
        tgt = rng.integers(0, n, len(idx))
        tgt = np.where(tgt == idx, (tgt + 1) % n, tgt)
        B = B + sp.coo_matrix((np.ones(len(idx)), (idx, tgt)), shape=(n, n))
        B = ((B + B.T) > 0).astype(np.float64).tocsr()
    p = Net.__new__(Net)
    p.name = net.name + f"_{kind}{q}"; p.A = B.tocsr(); p.n = n
    p.deg = np.asarray(p.A.sum(1)).ravel(); p.dbar = p.deg.mean()
    ld = np.log(p.deg); p.ld = (ld - ld.mean()) / (ld.std() + 1e-12)
    p.An = (sp.diags(1.0 / p.deg) @ p.A).tocsr(); p.comm = net.comm; p._K = None
    return p

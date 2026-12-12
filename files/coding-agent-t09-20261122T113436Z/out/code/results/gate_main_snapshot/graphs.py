"""Graph loading / generation. All graphs returned as symmetric scipy CSR 0/1 matrices on their largest connected component."""
import gzip, os, hashlib
import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

ROOT = os.environ.get("GATE_ROOT", os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ROOT, "data_raw")
CACHE = os.path.join(ROOT, "results", "cache")


def _sym_from_edges(n, r, c):
    r = np.asarray(r); c = np.asarray(c)
    m = r != c
    r, c = r[m], c[m]
    A = sp.coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)).tocsr()
    A = A + A.T
    A.data[:] = 1.0
    A.setdiag(0); A.eliminate_zeros()
    return A.tocsr()


def lcc(A):
    nc, lab = connected_components(A, directed=False)
    big = np.argmax(np.bincount(lab))
    keep = np.where(lab == big)[0]
    return A[keep][:, keep].tocsr(), keep


def load_stanford():
    p = os.path.join(RAW, "stanford", "socfb-Stanford3.mtx")
    with open(p) as f:
        lines = [l for l in f if not l.startswith("%")]
    n = int(lines[0].split()[0])
    e = np.loadtxt(lines[1:], dtype=np.int64) - 1
    return lcc(_sym_from_edges(n, e[:, 0], e[:, 1]))[0]


def load_egofb():
    p = os.path.join(RAW, "egofb", "facebook_combined.txt.gz")
    e = np.loadtxt(gzip.open(p), dtype=np.int64)
    n = int(e.max()) + 1
    return lcc(_sym_from_edges(n, e[:, 0], e[:, 1]))[0]


def sbm(n, deg, k, phi, rng):
    """k equal blocks; expected degree deg, expected fraction phi of edge endpoints inside own block."""
    b = np.repeat(np.arange(k), int(np.ceil(n / k)))[:n]
    rng.shuffle(b)
    m_in = n * deg * phi / 2
    m_out = n * deg * (1 - phi) / 2
    # within-block: pick uniformly random pairs in same block
    order = np.argsort(b, kind="stable"); sizes = np.bincount(b, minlength=k); starts = np.r_[0, np.cumsum(sizes)[:-1]]
    pairs_in = sizes * (sizes - 1) / 2
    cnt = rng.multinomial(int(round(m_in)), pairs_in / pairs_in.sum())
    rr, cc = [], []
    for blk in range(k):
        if cnt[blk] == 0: continue
        s = sizes[blk]
        a = rng.integers(0, s, cnt[blk]); c = rng.integers(0, s, cnt[blk])
        rr.append(order[starts[blk] + a]); cc.append(order[starts[blk] + c])
    a = rng.integers(0, n, int(round(m_out * 1.0)))
    c = rng.integers(0, n, len(a))
    keep = b[a] != b[c]
    rr.append(a[keep]); cc.append(c[keep])
    return _sym_from_edges(n, np.concatenate(rr), np.concatenate(cc))


def er(n, deg, rng):
    m = int(n * deg / 2)
    return _sym_from_edges(n, rng.integers(0, n, m), rng.integers(0, n, m))


def ba(n, deg, rng):
    import networkx as nx
    G = nx.barabasi_albert_graph(n, max(1, int(round(deg / 2))), seed=int(rng.integers(2**31)))
    e = np.array(G.edges())
    return _sym_from_edges(n, e[:, 0], e[:, 1])


def ws(n, deg, p, rng):
    import networkx as nx
    G = nx.watts_strogatz_graph(n, int(deg) // 2 * 2, p, seed=int(rng.integers(2**31)))
    e = np.array(G.edges())
    return _sym_from_edges(n, e[:, 0], e[:, 1])


def perturb(A, q, rng):
    """Observed graph: drop a fraction q of edges and add the same number of uniformly random edges."""
    if q <= 0: return A
    n = A.shape[0]
    U = sp.triu(A, 1).tocoo()
    m = U.nnz
    drop = rng.random(m) < q
    r, c = U.row[~drop], U.col[~drop]
    k = int(drop.sum())
    r = np.concatenate([r, rng.integers(0, n, k)]); c = np.concatenate([c, rng.integers(0, n, k)])
    return _sym_from_edges(n, r, c)


def louvain(A, seed, resolution=1.0, key=None):
    import networkx as nx
    os.makedirs(CACHE, exist_ok=True)
    fn = None
    if key is not None:
        fn = os.path.join(CACHE, f"louvain_{key}_{seed}_{resolution}.npy")
        if os.path.exists(fn): return np.load(fn)
    G = nx.from_scipy_sparse_array(A)
    comms = nx.community.louvain_communities(G, resolution=resolution, seed=seed)
    lab = np.empty(A.shape[0], dtype=np.int64)
    for i, cset in enumerate(comms): lab[list(cset)] = i
    if fn: np.save(fn, lab)
    return lab


def graph_id(A):
    h = hashlib.sha256(); h.update(A.indptr.tobytes()); h.update(A.indices.tobytes())
    return f"n{A.shape[0]}_m{A.nnz//2}_{h.hexdigest()[:10]}"


def louvain_capped(A, cap, seed=0, key=None):
    """Louvain (resolution 1); any community larger than `cap` nodes is re-partitioned recursively on its induced subgraph
    (raising the resolution until it splits; if it cannot be split it is kept). Returns integer labels."""
    os.makedirs(CACHE, exist_ok=True)
    fn = os.path.join(CACHE, f"lcap_{key}_{cap}_{seed}.npy") if key is not None else None
    if fn and os.path.exists(fn): return np.load(fn)
    lab = louvain(A, seed, 1.0, key=None if key is None else f"{key}")
    out = -np.ones(A.shape[0], dtype=np.int64); nxt = 0
    stack = [np.where(lab == c)[0] for c in range(lab.max() + 1)]
    while stack:
        idx = stack.pop()
        if len(idx) <= cap:
            out[idx] = nxt; nxt += 1; continue
        sub = A[idx][:, idx]
        done = False
        for res in (1.0, 2.0, 4.0, 8.0, 16.0):
            sl = louvain(sub, seed, res, key=None)
            if sl.max() >= 1:
                for c in range(sl.max() + 1): stack.append(idx[sl == c])
                done = True; break
        if not done:
            out[idx] = nxt; nxt += 1
    if fn: np.save(fn, out)
    return out

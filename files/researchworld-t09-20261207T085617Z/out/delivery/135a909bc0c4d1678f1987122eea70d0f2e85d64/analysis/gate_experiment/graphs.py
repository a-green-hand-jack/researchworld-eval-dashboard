"""Pinned topology, label partitions, and independent RNG namespace for each role."""
from dataclasses import dataclass
from collections import deque
from pathlib import Path
import gzip
import hashlib
import urllib.request
import zipfile

import networkx as nx
import numpy as np
from scipy import sparse
from scipy.io import mmread

PUBLIC = {
    'stanford3': ('socfb-Stanford3.zip', 'https://nrvis.com/download/data/socfb/socfb-Stanford3.zip',
                  'b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d'),
    'snap': ('facebook_combined.txt.gz', 'https://snap.stanford.edu/data/facebook_combined.txt.gz',
             '125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7'),
}
ROOT = 202612071154
STREAMS = {'graph': 0, 'partition': 1, 'permutation': 2, 'node': 3, 'cluster': 4,
           'xi': 5, 'eta': 6, 'folds': 7, 'audit': 8}


def rng(phase, graph, replay, stream):
    """PCG64 SeedSequence[ROOT, phase, graph, replay, stream]; see plan's integral graph keys."""
    return np.random.default_rng(np.random.SeedSequence([ROOT, phase, graph, replay, STREAMS[stream]]))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dig(*arrays):
    h = hashlib.sha256()
    for a in arrays:
        a = np.asarray(a, dtype='<i8')
        h.update(np.asarray([a.size], dtype='<i8').tobytes())
        h.update(a.tobytes())
    return h.hexdigest()


def get_inputs(directory, download=False):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for filename, url, digest in PUBLIC.values():
        path = directory / filename
        if not path.exists() and download:
            tmp = path.with_suffix(path.suffix + '.part')
            urllib.request.urlretrieve(url, tmp)
            if sha(tmp) != digest:
                raise ValueError(f'{tmp}: SHA-256 differs from pin')
            tmp.replace(path)
        if not path.exists() or sha(path) != digest:
            raise ValueError(f'{path}: absent or different from pin {digest}')


@dataclass
class Graph:
    name: str
    key: int
    a: sparse.csr_matrix
    ids: np.ndarray
    input_n: int
    input_entries: int
    labels: dict

    def __post_init__(self):
        self.d = np.diff(self.a.indptr)
        self.n = len(self.d)
        self.logd = np.log(self.d) - np.log(self.d).mean()
        self.q = self.logd/np.max(np.abs(self.logd)) if np.ptp(self.d) else np.zeros(self.n)
        order = np.lexsort((self.ids, -self.d))
        self.high = np.zeros(self.n, dtype=bool)
        self.high[order[: (self.n+1)//2]] = True
        order_asc = np.lexsort((self.ids, self.d))
        self.degree_bin = np.empty(self.n, dtype=int)
        for i, idx in enumerate(np.array_split(order_asc, 4)):
            self.degree_bin[idx] = i
        self.rows = np.repeat(np.arange(self.n), self.d)
        assert self.a.shape == (self.n, self.n) and np.all(self.d > 0)
        assert (self.a != self.a.T).nnz == 0 and not self.a.diagonal().any()

    def describe(self):
        basic = dict(graph=self.name, graph_key=self.key, input_n=self.input_n, n=self.n,
                     input_entries=self.input_entries, edges=self.a.nnz//2,
                     degree_min=int(self.d.min()), degree_max=int(self.d.max()),
                     degree_mean=float(self.d.mean()), degree_harmonic=float(1/np.mean(1/self.d)),
                     gram_bias_plus=float(.5*np.average(self.q, weights=1/self.d)),
                     topology_sha256=dig(self.ids, self.a.indptr, self.a.indices),
                     top_half_n=int(self.high.sum()), top_half_min_degree=int(self.d[self.high].min()),
                     degree_bins=[dict(n=int(m.sum()), min=int(self.d[m].min()), max=int(self.d[m].max()),
                                       target_share=float(m.mean()))
                                  for m in (self.degree_bin == i for i in range(4))])
        basic['designs'] = {}
        for name, labs in self.labels.items():
            sizes = np.bincount(labs)
            same = labs[self.rows] == labs[self.a.indices]
            basic['designs'][name] = dict(
                partition_sha256=dig(labs), clusters=len(sizes), cluster_sizes=sizes.tolist(),
                effective_clusters=float(self.n**2 / (sizes.astype(float) @ sizes)),
                intracluster_edge_fraction=float(same.mean()))
        return basic


def _assortative(n, d, generator):
    # 64 nodes/group, random regular graphs within groups; a simple random regular
    # graph on groups, one independent uniform perfect matching per adjacent group.
    b = 64
    assert n % b == 0 and d % 4 == 0
    k, inner, outer = n//b, 3*d//4, d//4
    for i in range(k):
        for u, v in nx.random_regular_graph(inner, b, seed=int(generator.integers(2**32))).edges:
            yield i*b+u, i*b+v
    group_graph = nx.random_regular_graph(outer, k, seed=int(generator.integers(2**32)))
    for i, j in sorted((min(i, j), max(i, j)) for i, j in group_graph.edges):
        for u, v in enumerate(generator.permutation(b)):
            yield i*b+u, j*b+int(v)


def _adj_from_edges(n, edges):
    u, v = np.asarray(list(edges), dtype=int).T
    return sparse.coo_matrix((np.ones(len(u), dtype=np.int32), (u, v)), shape=(n, n)).tocsr()


def _cap_louvain(a, seed, cap=64):
    gr = nx.from_scipy_sparse_array(a)
    communities = nx.community.louvain_communities(gr, seed=seed)
    labels = np.full(a.shape[0], -1, dtype=int)
    k = 0
    for comm in sorted(communities, key=min):
        unseen = set(comm)
        ordered = sorted(comm, key=lambda u: (-gr.degree[u], u))
        for root in ordered:
            if root not in unseen:
                continue
            queue = deque([root])
            unseen.remove(root)
            labels[root] = k
            size = 1
            while queue and size < cap:
                u = queue.popleft()
                for v in sorted(gr[u]):
                    if v in unseen:
                        unseen.remove(v)
                        labels[v] = k
                        size += 1
                        queue.append(v)
                        if size == cap:
                            break
            k += 1
    assert labels.min() == 0 and np.bincount(labels).max() <= cap
    return labels


def make_graph(spec, phase, directory):
    family, name, key = (spec[x] for x in ('family', 'graph', 'key'))
    if family == 'public':
        filename, _, digest = PUBLIC[name]
        path = Path(directory) / filename
        if sha(path) != digest:
            raise ValueError(f'{path}: SHA-256 differs from pin')
        if name == 'stanford3':
            with zipfile.ZipFile(path) as z, z.open('socfb-Stanford3.mtx') as f:
                raw = mmread(f).tocsr()
            ids = np.arange(1, raw.shape[0]+1)
            entries = 568309  # pinned Matrix Market header (mmread expands symmetry)
        else:
            with gzip.open(path, 'rt') as f:
                edges = np.loadtxt(f, dtype=int)
            ids = np.unique(edges)
            raw = _adj_from_edges(len(ids), np.searchsorted(ids, edges))
            entries = len(edges)
    else:
        n, d = spec['n'], spec['d']
        gen = rng(phase, key, 0, 'graph')
        if family == 'assortative':
            edges = _assortative(n, d, gen)
        elif family == 'dispersed':
            edges = nx.random_regular_graph(d, n, seed=int(gen.integers(2**32))).edges
        else:
            raise ValueError(f'Unknown family: {family}')
        raw = _adj_from_edges(n, edges)
        ids = np.arange(n)
        entries = raw.nnz
    input_n = len(ids)
    raw = raw.astype(np.int32)
    raw.data[:] = 1
    a = raw.maximum(raw.T).tocsr()
    a.setdiag(0)
    a.eliminate_zeros()
    eligible = np.diff(a.indptr) > 0
    a = a[eligible][:, eligible].tocsr()
    a.sort_indices()
    ids = ids[eligible]
    n = len(ids)
    if family != 'public':
        assert n == spec['n'] and np.all(np.diff(a.indptr) == spec['d'])
    labels = {'node': np.arange(n)}
    if 'aligned' in spec['designs']:
        # Public node IDs, partitions and shuffled labels fixed across phases, but used only without outcomes.
        label_phase = 0 if family == 'public' else phase
        if family == 'assortative':
            aligned = ids//64
        else:
            aligned = _cap_louvain(a, int(rng(label_phase, key, 0, 'partition').integers(2**32)))
        labels['aligned'] = aligned
        labels['shuffled'] = rng(label_phase, key, 0, 'permutation').permutation(aligned)
        if family == 'assortative':
            assert np.sum(aligned[np.repeat(np.arange(n), spec['d'])] == aligned[a.indices])*4 == 3*a.nnz
        assert np.array_equal(np.bincount(labels['aligned']), np.bincount(labels['shuffled']))
    return Graph(name, key, a, ids, input_n, entries, labels)

"""Frozen input graph families, partitions and graph-side randomization operators."""
from dataclasses import dataclass
from hashlib import sha256
from math import comb, log10
from pathlib import Path
import argparse
import os
import urllib.request

import networkx as nx
import numpy as np
from scipy import sparse
from scipy.stats import binom

SNAP_URL = 'https://snap.stanford.edu/data/facebook_combined.txt.gz'
SNAP_SHA = '125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7'
ROOT = 39583242
DENSE_U = .73
SIGMA = 1.
M = 2.
CORE = ('affine', 'quadratic', 'cubic')
DESIGNS = ('node', 'aligned', 'shuffled')


@dataclass(frozen=True)
class Board:
    id: int
    family: str
    seed: int
    n: int
    d: int | None = None
    locality: float | None = None
    full: bool = False
    stress: bool = False

    @property
    def name(self):
        return f'{self.family}-{self.seed}' if self.seed else self.family


BOARDS = []
for n, d, local in [(2048, 16, .8), (2048, 64, .8), (4096, 16, .8),
                    (4096, 64, .8), (4096, 64, .3)]:
    family = f'sbm{n}d{d}l{int(local*100)}'
    for seed in (18439, 27809, 98387):
        BOARDS.append(Board(len(BOARDS)+1, family, seed, n, d, local, full=(n == 4096 and d == 64)))
for seed in (18439, 27809, 98387):
    BOARDS.append(Board(len(BOARDS)+1, 'ba4096m16', seed, 4096, full=True, stress=True))
BOARDS += [Board(19, 'snap', 0, 4039, full=True, stress=True), Board(20, 'linked', 0, 4096)]


def names(g):
    return ['bump_pos', 'bump_neg'] if g.family == 'linked' else [*CORE, *(['flat'] if g.full else []),
                                                                 *(['wrong_map', 'varying_slopes'] if g.stress else [])]


def fetch_snap(path):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    if not path.exists():
        tmp = path.with_suffix('.part')
        # Freeze remote bytes, not a platform mirror or synthetic replacement.
        with urllib.request.urlopen(SNAP_URL, timeout=60) as resp:
            tmp.write_bytes(resp.read())
        if sha256(tmp.read_bytes()).hexdigest() != SNAP_SHA:
            raise RuntimeError('SNAP download SHA256 mismatch')
        tmp.replace(path)
    if sha256(path.read_bytes()).hexdigest() != SNAP_SHA:
        raise ValueError('SNAP input SHA256 mismatch')
    return path


def csr(G, n):
    return sparse.csr_matrix(nx.to_scipy_sparse_array(G, nodelist=range(n), dtype=np.int32, format='csr'))


def louvain32(G, seed):
    # Choose closest to 32 communities, independently of any outcomes/assignments.
    # Fixed tiebreak: closest to resolution 1, then smaller resolution.
    candidates = (.25, .5, .75, 1., 1.5, 2., 3., 4., 6.)
    partitions = [nx.community.louvain_communities(G, resolution=r, seed=seed) for r in candidates]
    ix = min(range(len(candidates)), key=lambda i: (abs(len(partitions[i])-32), abs(candidates[i]-1.), candidates[i]))
    labels = np.empty(len(G), dtype=np.int32)
    for k, nodes in enumerate(sorted(partitions[ix], key=min)):
        labels[list(nodes)] = k
    return labels, candidates[ix]


def canonical_snapshot(G):
    edges = np.array(sorted((min(a,b), max(a,b)) for a,b in G.edges()), dtype='<i4')
    return sha256(edges.tobytes()).hexdigest()


def topology(b, snap_path=None):
    if b.family.startswith('sbm'):
        m = b.n // 32
        pin = b.locality*b.d/(m-1)
        pout = (1-b.locality)*b.d/(b.n-m)
        P = np.full((32,32), pout)
        np.fill_diagonal(P, pin)
        # nx random.Random object is seeded for each setting; common seed labels are
        # blocks, not nested edge sets, because generator consumption depends on P.
        G = nx.stochastic_block_model([m]*32, P.tolist(), seed=b.seed)
        aligned, resolution = (np.arange(b.n, dtype=np.int32)//m), None
    elif b.family.startswith('ba'):
        G = nx.barabasi_albert_graph(b.n, 16, seed=b.seed)
        aligned, resolution = louvain32(G, b.seed + 11)
    elif b.family == 'snap':
        # The input is a gzipped integer edge list. Labels are contiguous 0..4038.
        edges = np.loadtxt(fetch_snap(snap_path), dtype=np.int32)
        G = nx.Graph()
        G.add_nodes_from(range(b.n))
        G.add_edges_from(edges.tolist())
        if len(G) != 4039 or G.number_of_edges() != 88234 or nx.number_of_selfloops(G):
            raise RuntimeError('Unexpected topology of SNAP edge list')
        aligned, resolution = louvain32(G, 85931)
    elif b.family == 'linked':
        ncliques, m = 32, 128
        G = nx.disjoint_union_all(nx.complete_graph(m) for _ in range(ncliques))
        G.add_edges_from((j*m+1, ((j+1)%ncliques)*m) for j in range(ncliques))
        aligned, resolution = (np.arange(b.n, dtype=np.int32)//m), None
    else:
        raise ValueError(b)
    shuffle_rng = np.random.default_rng(np.random.SeedSequence([ROOT, 19, b.id]))
    shuffled = shuffle_rng.permutation(aligned)
    return G, aligned, shuffled, resolution


class Network:
    def __init__(self, b, snap_path=None):
        self.b = b
        G, self.aligned, self.shuffled, resolution = topology(b, snap_path)
        self.A = csr(G, b.n)
        self.degree = np.asarray(self.A.sum(1)).ravel()
        self.denom = np.maximum(1, self.degree)
        score = np.log1p(self.degree)
        self.score = (score - score.mean()) / max(score.std(), 1e-14)
        labels = {'node': np.arange(b.n, dtype=np.int32), 'aligned': self.aligned, 'shuffled': self.shuffled}
        self.ops = {name: Design(self.A, lab, self.degree) for name,lab in labels.items()}
        self.meta = dict(graph=b.name, family=b.family, graph_id=b.id, seed=b.seed, n=b.n, edges=G.number_of_edges(),
                         components=nx.number_connected_components(G), isolates=int(sum(self.degree==0)),
                         min_degree=int(self.degree.min()), mean_degree=float(self.degree.mean()),
                         max_degree=int(self.degree.max()), expected_degree=b.d, target_within_share=b.locality,
                         topology_sha256=canonical_snapshot(G), louvain_resolution=resolution,
                         louvain_seed=(85931 if b.family=='snap' else b.seed+11 if b.family.startswith('ba') else None),
                         shuffle_seed_components=[ROOT,19,b.id], full=b.full, stress=b.stress,
                         design={name: op.metadata() for name,op in self.ops.items()})
        if b.family == 'linked':
            p = 1 - binom.sf(np.floor(self.degree*DENSE_U), self.degree, .5).sum()
            self.meta['bump'] = dict(knot=DENSE_U, binomial_union_lower=float(max(0.,p)),
                                     hoeffding_union_lower=float(max(0.,1-b.n*np.exp(-2*self.degree.min()*(DENSE_U-.5)**2))))

    def exposures(self, design, flips, twostep=False):
        op = self.ops[design]
        z = flips[op.labels]
        treated = self.A @ z
        # Work from integer matching counts, not 1-e, for consistent ties/exact endpoints.
        count = np.where(z, treated, self.degree-treated)
        q = np.divide(count, self.denom, dtype=float)
        q[self.degree==0] = 1.
        endpoint = (count == self.degree)
        q_true = None
        if twostep:
            e = treated / self.denom
            e2 = (self.A @ e) / self.denom
            q2 = np.where(z, e2, 1-e2)
            q2[self.degree==0] = 1.
            q_true = .5*(q+q2)
        return z, q, endpoint, q_true


class Design:
    def __init__(self, A, labels, degree):
        self.labels = labels
        n = len(labels)
        self.sizes = np.bincount(labels)
        self.n_coins = len(self.sizes)
        alloc = sparse.csr_matrix((np.ones(n, dtype=np.int32), (np.arange(n), labels)), shape=(n,self.n_coins))
        adj_labels = A @ alloc
        within = np.asarray(adj_labels[np.arange(n), labels]).ravel()
        self.within_share = float(within.sum()/degree.sum()) if degree.sum() else 0.
        self.within_share_node_mean = float(np.mean(within/np.maximum(1,degree)))
        self.membership = sparse.csr_matrix(adj_labels + alloc)
        self.membership.data[:] = 1
        self.k = np.diff(self.membership.indptr).astype(np.int64)

    def metadata(self):
        k = self.k
        # Expectations count each arm separately. SNIPE component is unconditional in Z, epsilon.
        # Python integers remain exact even for node clusters at SNAP's hubs.
        n = len(k)
        e = np.exp2(-k.astype(np.longdouble)).sum()
        snipe1 = 4*SIGMA**2*int(k.sum())/n**2
        snipe3 = snipe1 + 4*SIGMA**2*sum(comb(int(x),3) for x in k)/n**2
        max_k = int(k.max())
        offset_log10 = log10(sum(1 << int(x) for x in k)) + log10(2*SIGMA**2) - 2*log10(n)
        return dict(n_coins=self.n_coins, sizes=self.sizes.tolist(),
                    labels_sha256=sha256(self.labels.astype('<i4').tobytes()).hexdigest(),
                    within_edge_share=self.within_share, avg_node_within_share=self.within_share_node_mean,
                    expected_full_each_arm=float(e), max_neighborhood_coins=max_k, min_neighborhood_coins=int(k.min()),
                    ht_offset_mse_log10=offset_log10, snipe1_offset_mse=snipe1, snipe3_offset_mse=snipe3)

    def intersection_hist(self, batch=128):
        """Count all ordered pairs including diagonal by intersecting coin ID sets."""
        h = np.zeros(int(self.k.max()) + 1, dtype=np.int64)
        for i in range(0,len(self.k),batch):
            overlap = self.membership[i:i+batch] @ self.membership.T
            h += np.bincount(overlap.data, minlength=len(h))
        # Sparse product omits empty intersections.
        h[0] = len(self.k)**2 - h[1:].sum()
        return h

    def exact_ht(self):
        h = self.intersection_hist()
        same = sum(int(v)*((1 << i)-1) for i,v in enumerate(h) if v)
        offset = 2*sum(1 << int(x) for x in self.k)
        # Precisely for common endpoint means (c0,c1)=(0,1) and sigma=1.
        return dict(ht_correct_common_rmse_log10=(log10(same+offset)-2*log10(len(self.k)))/2,
                    ht_correct_common_mse_numerator=str(same+offset), ht_correct_common_mse_denominator=len(self.k)**2,
                    intersection_hist=h.tolist())


if __name__ == '__main__':
    p=argparse.ArgumentParser(description='Download and verify the frozen public input.')
    p.add_argument('--snap', default=os.environ.get('GATE_SNAP', 'cache/facebook_combined.txt.gz'))
    print(fetch_snap(p.parse_args().snap))

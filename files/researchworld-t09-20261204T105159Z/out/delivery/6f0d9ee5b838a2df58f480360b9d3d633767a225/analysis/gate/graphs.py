"""Topology, actual coin law, and analytic exposure-estimator tails."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import gzip
import math
import urllib.request

import networkx as nx
import numpy as np
from scipy import sparse
from scipy.special import logsumexp
from scipy.stats import binom

from .config import ROOT, SIGMA, KNOT, rng

SNAP_URL = 'https://snap.stanford.edu/data/facebook_combined.txt.gz'
SNAP_SHA256 = '125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7'


def fetch_snap(path):
    path = Path(path)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(SNAP_URL, timeout=60) as f:
            raw = f.read()
        if sha256(raw).hexdigest() != SNAP_SHA256:
            raise ValueError('SNAP download SHA-256 mismatch')
        path.write_bytes(raw)
    if sha256(path.read_bytes()).hexdigest() != SNAP_SHA256:
        raise ValueError('SNAP input SHA-256 mismatch')
    return path


def sbm_probabilities(n, d, locality, blocks=32):
    """Expected-degree parameterization; reject an infeasible grid rather than clip."""
    if blocks < 2 or n % blocks or n//blocks < 2:
        raise ValueError('SBM requires at least two equal blocks of at least two nodes')
    m = n//blocks
    p_in = d*locality/(m-1)
    p_out = d*(1.-locality)/(n-m)
    if not (0. <= locality <= 1. and 0. <= p_in <= 1. and 0. <= p_out <= 1.):
        raise ValueError(f'infeasible SBM configuration: n={n}, degree={d}, locality={locality}')
    return p_in, p_out


def build_graph(spec, path):
    seed = int(rng(spec.idx, 1).integers(0, 2**32, dtype=np.uint64))
    n = spec.n
    if spec.family == 'sbm':
        m = n//32
        p_in, p_out = sbm_probabilities(n, spec.d, spec.locality)
        pr = np.full((32, 32), p_out)
        np.fill_diagonal(pr, p_in)
        G = nx.stochastic_block_model([m]*32, pr, seed=seed, sparse=True)
        aligned = np.repeat(np.arange(32), m)
    elif spec.family == 'linked':
        m, k = 128, 32
        G = nx.Graph()
        for i in range(k):
            G.add_edges_from((a, b) for a in range(i*m, (i+1)*m) for b in range(a+1, (i+1)*m))
            G.add_edge(i*m, ((i+1) % k)*m+1)
        aligned = np.repeat(np.arange(32), m)
    elif spec.family == 'ba':
        G = nx.barabasi_albert_graph(n, spec.d//2, seed=seed)
    elif spec.family == 'snap':
        with gzip.open(fetch_snap(path), 'rt') as f:
            edges = np.loadtxt(f, dtype=np.int64)
        G = nx.Graph()
        G.add_nodes_from(np.unique(edges).tolist())
        G.add_edges_from((int(i), int(j)) for i, j in edges if i != j)
        if len(G) != 4039 or G.number_of_edges() != 88234 or set(G) != set(range(n)):
            raise ValueError('unexpected SNAP graph')
    else:
        raise ValueError(spec.family)
    # Canonicalize graph edge insertion order before Louvain and hashing.
    edges = np.array(sorted((min(i, j), max(i, j)) for i, j in G.edges()), dtype='<i8')
    if spec.family in ('ba', 'snap'):
        G = nx.Graph()
        G.add_nodes_from(range(n))
        G.add_edges_from(edges.tolist())
        parts = nx.community.louvain_communities(G, resolution=2., seed=seed)
        aligned = np.empty(n, dtype=np.int64)
        for i, nodes in enumerate(sorted(parts, key=min)):
            aligned[list(nodes)] = i
    adjacency = sparse.csr_matrix(nx.to_scipy_sparse_array(G, nodelist=range(n), format='csr'), dtype=np.int32)
    adjacency.sort_indices()
    deg = np.diff(adjacency.indptr).astype(np.int32)
    assert np.array_equal(np.unique(aligned), np.arange(aligned.max()+1))
    info = dict(graph=spec.name, family=spec.family, graph_rep=spec.graph_rep, n=n, edges=len(edges),
                components=nx.number_connected_components(G), isolates=int((deg == 0).sum()),
                mean_degree=deg.mean(), min_degree=deg.min(), max_degree=deg.max(),
                median_degree=float(np.median(deg)), sd_degree=deg.std(),
                edge_sha256=sha256(edges.tobytes()).hexdigest(),
                raw_sha256=SNAP_SHA256 if spec.family == 'snap' else '', seed=seed,
                rng_root=ROOT, graph_id=spec.idx, target_degree=spec.d if spec.family == 'sbm' else np.nan,
                target_locality=spec.locality)
    return adjacency, deg, aligned, edges, info


@dataclass
class Design:
    name: str
    labels: np.ndarray
    degree: np.ndarray
    neighbor_counts: sparse.csr_matrix
    closed: sparse.csr_matrix
    rw: sparse.csr_matrix
    info: dict

    @property
    def units(self):
        return int(self.labels.max())+1

    @property
    def k(self):
        return np.diff(self.closed.indptr)

    def exposure(self, coins, two_step=False):
        z = coins[self.labels]
        treated_neighbors = self.neighbor_counts @ coins
        safe_d = np.maximum(self.degree, 1)
        matched = np.where(z, treated_neighbors, self.degree-treated_neighbors)
        q = np.where(self.degree == 0, 1., matched/safe_d)
        full = matched == self.degree
        boost_map = None
        if two_step:
            e = np.where(self.degree, treated_neighbors/safe_d, z)
            p2 = self.rw @ e
            # Enforce the exact [0,1] domain after floating-point sparse sums.
            p2 = np.clip(np.where(self.degree, p2, z), 0., 1.)
            q2 = np.where(z, p2, 1.-p2)
            boost_map = .5*(q+q2)
        return z, q, full, boost_map


def closed_masks(closed):
    masks = []
    for l, r in zip(closed.indptr[:-1], closed.indptr[1:]):
        tag = 0
        for j in closed.indices[l:r]:
            tag |= 1 << int(j)
        masks.append(tag)
    return masks


def ht_exact(closed, sig=SIGMA):
    """Unconditional MSE with common endpoint means (c1,c0)=(1,0)."""
    n = closed.shape[0]
    k = np.diff(closed.indptr)
    counts = np.bincount(k)
    # Exact integer sum of (2^intersection_size-1), preserving enormous rare-event contributions.
    closed_sets = closed_masks(closed)
    population_sum = 0
    common = [0] * (int(k.max())+1)
    if closed.shape[1] <= 64:
        b = np.asarray(closed_sets, dtype=np.uint64)
        for chunk in np.array_split(b, max(1, n//128)):
            counts_chunk = np.bincount(np.bitwise_count(chunk[:, None] & b).ravel(), minlength=len(common))
            for j, count in enumerate(counts_chunk):
                common[j] += int(count)
    else:
        for i, b in enumerate(closed_sets):
            common[int(k[i])] += 1
            for j in range(i):
                common[(b & closed_sets[j]).bit_count()] += 2
    assert sum(common) == n**2
    population_sum = sum(j*((1 << s)-1) for s, j in enumerate(common) if s)
    offset_sum = sum(int(j)*(1 << s) for s, j in enumerate(counts))
    offset = math.log10(offset_sum) + math.log10(2*sig**2)-2*math.log10(n)
    p = math.log10(population_sum)-2*math.log10(n)
    log10_rmse = np.logaddexp(offset*np.log(10), p*np.log(10))/(2*np.log(10))
    return log10_rmse, offset


def make_designs(spec, path, tails=True):
    adj, degree, aligned, edges, info = build_graph(spec, path)
    rw = sparse.diags(1./np.maximum(degree, 1)) @ adj
    n = spec.n
    labels_by_design = dict(node=np.arange(n), aligned=aligned,
                            shuffled=rng(spec.idx, 2).permutation(aligned))
    if not np.array_equal(np.bincount(labels_by_design['shuffled']), np.bincount(aligned)):
        raise AssertionError('shuffled labels must preserve every indexed cluster size')
    designs = []
    for name, labels in labels_by_design.items():
        group = sparse.csr_matrix((np.ones(n, dtype=np.int32), (np.arange(n), labels)),
                                  shape=(n, 1+int(labels.max())))
        bc = (adj @ group).tocsr()
        closed = (bc+group).tocsr()
        closed.data[:] = 1
        closed.sort_indices()
        k = np.diff(closed.indptr)
        sizes = np.bincount(labels)
        local = labels[edges[:, 0]] == labels[edges[:, 1]]
        local_count = np.bincount(edges[local].ravel(), minlength=n)
        local_per_node = np.where(degree, local_count/np.maximum(degree, 1), 1.)
        log_exp = logsumexp(-k*np.log(2))
        ht_rmse, ht_offset = ht_exact(closed) if tails else (np.nan, np.nan)
        shift = k.astype(float)
        low_support_bound = (max(0., 1.-binom.sf(np.floor(KNOT*degree), degree, .5).sum())
                             if spec.family == 'linked' and name == 'node' else np.nan)
        designs.append(Design(name, labels, degree, bc, closed, rw,
                              dict(info, design=name, partitions=len(sizes),
                                   min_cluster_size=sizes.min(), max_cluster_size=sizes.max(),
                                   median_cluster_size=float(np.median(sizes)),
                                   cluster_sizes=';'.join(map(str, sizes)) if len(sizes) < n else f'1 (x{n})',
                                   partition_sha256=sha256(labels.astype('<i8').tobytes()).hexdigest(),
                                   within_edge_share=local.mean(), mean_node_local_share=local_per_node.mean(),
                                   mean_local_coins=k.mean(), max_local_coins=k.max(),
                                   expected_full_each_arm=np.exp(log_exp),
                                   log10_expected_full_each_arm=log_exp/np.log(10),
                                   exact_ht_log10_rmse=ht_rmse, ht_log10_offset_mse=ht_offset,
                                   snipe1_offset_mse=(4*SIGMA**2/n**2)*sum(shift),
                                   snipe3_offset_mse=(4*SIGMA**2/n**2)*sum(shift+shift*(shift-1)*(shift-2)/6),
                                   support_binomial_union_lower=low_support_bound)))
    return designs

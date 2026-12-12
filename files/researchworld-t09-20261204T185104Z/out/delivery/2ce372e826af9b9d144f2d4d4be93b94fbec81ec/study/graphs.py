"""Graph snapshots, synthetic ensembles, deterministic partitions and exposure probabilities."""
from functools import lru_cache
import hashlib
from pathlib import Path
from urllib.request import urlopen
import zipfile
import gzip

import networkx as nx
import numpy as np
import scipy.sparse as sp
from scipy.io import mmread

PUBLIC = {
    'snap': ('https://snap.stanford.edu/data/facebook_combined.txt.gz',
             '125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7'),
    'stanford': ('https://nrvis.com/download/data/socfb/socfb-Stanford3.zip',
                 'b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d'),
}


def snapshot(kind, directory, fetch=False):
    url, digest = PUBLIC[kind]
    file = Path(directory) / url.rsplit('/', 1)[1]
    if not file.exists() and fetch:
        file.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(url, timeout=60) as handle:
            data = handle.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'{url} SHA-256 mismatch')
        file.write_bytes(data)
    if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
        raise ValueError(f'{file} SHA-256 mismatch')
    return file


def graph(kind, n, d, seed, directory):
    if kind == 'regular':
        g = nx.random_regular_graph(d, n, seed=seed)
    elif kind == 'ba':
        g = nx.barabasi_albert_graph(n, d // 2, seed=seed)
    elif kind == 'ws':
        g = nx.watts_strogatz_graph(n, d, p=.05, seed=seed)
    elif kind in ('sbm', 'diffuse'):
        k = 12
        sizes = [n // k] * k
        f = .9 if kind == 'sbm' else .35
        p = np.full((k, k), d * (1-f) / (n - sizes[0]))
        np.fill_diagonal(p, d * f / (sizes[0]-1))
        g = nx.stochastic_block_model(sizes, p, seed=seed, sparse=True)
    elif kind == 'snap':
        with gzip.open(snapshot(kind, directory), 'rt') as f:
            g = nx.read_edgelist(f, nodetype=int)
    elif kind == 'stanford':
        with zipfile.ZipFile(snapshot(kind, directory)) as z, z.open('socfb-Stanford3.mtx') as f:
            a = sp.csr_array(mmread(f))
        g = nx.from_scipy_sparse_array(a)
    else:
        raise ValueError(kind)
    g.remove_edges_from(list(nx.selfloop_edges(g)))
    g.remove_nodes_from(list(nx.isolates(g)))
    g = nx.convert_node_labels_to_integers(g, ordering='sorted')
    a = nx.to_scipy_sparse_array(g, nodelist=np.arange(len(g)), weight=None, dtype='float64', format='csr')
    a.sort_indices()
    return g, a


def partition(g, seed, resolution=2):
    communities = nx.community.louvain_communities(g, resolution=resolution, seed=seed, weight=None)
    c = np.empty(len(g), dtype=int)
    for j, members in enumerate(sorted(communities, key=min)):
        c[list(members)] = j
    return c


@lru_cache(maxsize=40000)
def counts(weights):
    """Probability mass of sum of independent Bernoulli(1/2) cluster sizes."""
    p = np.array([1.])
    for w in weights:
        q = np.zeros(len(p) + w)
        q[:len(p)] += .5 * p
        q[w:] += .5 * p
        p = q
    return p


def support(a, g):
    """Distinct closed-neighborhood clusters and exact exposure probabilities."""
    n = len(g)
    membership = sp.csr_array((np.ones(n), (np.arange(n), g)), shape=(n, max(g)+1))
    multiplicity = (a @ membership).tocsr()
    closed = (multiplicity + membership).tocsr()
    closed.data.fill(1.)
    k = np.diff(closed.indptr)
    p_full = np.exp2(-k.astype(float))
    p_relaxed, p_hidden = np.zeros((2, n))
    for i in range(n):
        lo, hi = multiplicity.indptr[i:i+2]
        ix = multiplicity.indices[lo:hi]
        sizes = multiplicity.data[lo:hi].astype(int)
        other = ix != g[i]
        own = int(sizes[~other].sum())
        d = int(sizes.sum())
        p_relaxed[i] = .5 * counts(tuple(sorted(sizes[other])))[max(0, (3*d+3)//4-own):].sum()
        p_hidden[i] = counts(tuple(sorted(sizes)))[4*d//5+1:].sum()
    return closed, k, p_full, p_relaxed, p_hidden


def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('directory')
    args = p.parse_args()
    for kind in PUBLIC:
        print(snapshot(kind, args.directory, fetch=True))


if __name__ == '__main__':
    main()

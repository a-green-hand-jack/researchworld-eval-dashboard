"""Network topologies: public graphs and seeded synthetic graphs, reduced to their largest component."""

import gzip
import zipfile
from pathlib import Path

import networkx as nx
import numpy as np
import scipy.sparse as sp


def _largest_component(G):
    G = G.subgraph(max(nx.connected_components(G), key=len)).copy()
    return nx.convert_node_labels_to_integers(G, ordering="sorted")


def load_stanford3(raw_dir):
    """Facebook100 socfb-Stanford3 from the Matrix Market file in the archive (CC BY-SA)."""
    with zipfile.ZipFile(Path(raw_dir) / "socfb-Stanford3.zip") as zf:
        lines = zf.read("socfb-Stanford3.mtx").decode().splitlines()
    body = [line.split() for line in lines if line and not line.startswith("%")]
    edges = [(int(a) - 1, int(b) - 1) for a, b, *_ in body[1:] if a != b]
    G = nx.Graph()
    G.add_edges_from(edges)
    return _largest_component(G)


def load_ego_facebook(raw_dir):
    """SNAP ego-Facebook edge list (McAuley & Leskovec, NIPS 2012)."""
    with gzip.open(Path(raw_dir) / "facebook_combined.txt.gz", "rt") as fh:
        edges = [tuple(map(int, line.split())) for line in fh if line.strip()]
    G = nx.Graph()
    G.add_edges_from(e for e in edges if e[0] != e[1])
    return _largest_component(G)


def synthetic(name, n, seed):
    """Seeded synthetic topologies; mean degree is set to match the design table."""
    rng = np.random.default_rng(seed)
    if name == "sbm_sparse" or name == "sbm_dense":
        k = 5
        sizes = [n // k] * k
        mean_deg = 10 if name == "sbm_sparse" else 50
        p_in = 0.8 * mean_deg / (n / k)
        p_out = 0.2 * mean_deg / (n - n / k)
        probs = np.full((k, k), p_out)
        np.fill_diagonal(probs, p_in)
        G = nx.stochastic_block_model(sizes, probs, seed=int(rng.integers(2**31)))
    elif name == "ba":
        G = nx.barabasi_albert_graph(n, 5, seed=int(rng.integers(2**31)))
    elif name == "ws":
        G = nx.connected_watts_strogatz_graph(n, 10, 0.1, seed=int(rng.integers(2**31)))
    else:
        raise ValueError(name)
    return _largest_component(G)


def to_csr(G):
    """Symmetric binary adjacency without self-loops, as CSR."""
    A = nx.to_scipy_sparse_array(G, format="csr", dtype=float)
    return sp.csr_matrix(A)


def rewire_swaps(A, q, rng):
    """Observed graph with a fraction q of its edges replaced: q m / 2 degree-preserving double edge swaps, m the number of
    undirected edges (pre-registration rev. 11, H4). Degrees are kept; the swap draws come from rng."""
    G = nx.from_scipy_sparse_array(A)
    swaps = int(round(q * G.number_of_edges() / 2))
    nx.double_edge_swap(G, nswap=swaps, max_tries=100 * swaps + 1000, seed=int(rng.integers(2**31)))
    return to_csr(G)


def row_normalized(A):
    """Walk matrix D^{-1} A; every unit has degree at least one after taking the largest component."""
    d = np.asarray(A.sum(axis=1)).ravel()
    return sp.diags(1.0 / d) @ A

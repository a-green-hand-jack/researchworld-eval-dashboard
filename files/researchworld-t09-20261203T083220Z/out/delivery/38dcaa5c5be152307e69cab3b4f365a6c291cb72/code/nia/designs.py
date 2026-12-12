"""Randomization designs: Bernoulli and graph-cluster randomization."""
import numpy as np
import networkx as nx


def bernoulli(n, p, R, rng):
    return (rng.random((n, R)) < p).astype(np.float64)


def louvain_labels(A, resolution, seed=0):
    G = nx.from_scipy_sparse_array(A)
    comms = nx.community.louvain_communities(G, resolution=resolution, seed=seed)
    lab = np.empty(A.shape[0], dtype=np.int64)
    for c, nodes in enumerate(comms):
        lab[list(nodes)] = c
    return lab


def cluster(labels, p, R, rng):
    k = labels.max() + 1
    T = (rng.random((k, R)) < p).astype(np.float64)
    for r in range(R):  # condition on both arms being non-empty
        while T[:, r].sum() in (0, k):
            T[:, r] = rng.random(k) < p
    return T[labels]


def cluster_stats(A, labels):
    """Fraction of edges inside clusters, number and mean size of clusters."""
    r, c = A.nonzero()
    k = labels.max() + 1
    return dict(n_clusters=int(k), mean_size=len(labels) / k, within=float((labels[r] == labels[c]).mean()))

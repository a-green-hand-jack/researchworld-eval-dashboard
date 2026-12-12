import numpy as np


def bernoulli(n, p, rng, **_):
    return (rng.random(n) < p).astype(np.float64)


def cluster(labels, p, rng):
    k = labels.max() + 1
    zc = (rng.random(k) < p).astype(np.float64)
    return zc[labels]


def draw(design, g, rng, labels_cache):
    """design: ('bern', p) | ('clus', p, resolution)"""
    kind = design[0]
    p = design[1]
    if kind == "bern":
        return bernoulli(g.n, p, rng)
    if kind == "clus":
        lab = labels_cache(design[2])
        return cluster(lab, p, rng)
    raise ValueError(kind)

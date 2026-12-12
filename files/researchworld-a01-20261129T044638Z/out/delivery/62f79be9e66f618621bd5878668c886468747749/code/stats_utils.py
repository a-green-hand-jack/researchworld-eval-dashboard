"""Small statistics helpers: cluster bootstrap (resample clusters of targets, e.g. by family)."""
import numpy as np

def family_of(board, name):
    """cluster label of a target: organisation (HELM: first token of the model name; OLB: owner part of the hub id)"""
    if board == "helm": return name.split()[0].split("-")[0].lower()
    return name.split("_")[0].lower()

def cluster_boot(x, clusters, stat=np.mean, B=2000, seed=0, alpha=0.05):
    """(estimate, lo, hi) of stat(x) with a percentile cluster bootstrap over `clusters`"""
    x = np.asarray(x, float); c = np.asarray(clusters)
    u, inv = np.unique(c, return_inverse=True)
    groups = [np.flatnonzero(inv == i) for i in range(len(u))]
    rng = np.random.default_rng(seed); out = np.empty(B)
    for b in range(B):
        pick = rng.integers(0, len(u), len(u))
        idx = np.concatenate([groups[i] for i in pick])
        out[b] = stat(x[idx])
    return float(stat(x)), float(np.nanpercentile(out, 100 * alpha / 2)), float(np.nanpercentile(out, 100 * (1 - alpha / 2)))

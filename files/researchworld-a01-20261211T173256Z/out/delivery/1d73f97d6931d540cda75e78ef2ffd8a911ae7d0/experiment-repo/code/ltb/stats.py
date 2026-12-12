"""Cluster bootstrap helpers: resample whole clusters (incumbent or family) with replacement."""
import numpy as np

def cluster_boot(values, clusters, stat=np.mean, n=2000, seed=0):
    """values: (n,) or (n,k) array; clusters: (n,) labels. Returns (point, lo, hi) of stat over rows, 95% percentile CI."""
    v = np.asarray(values, float); c = np.asarray(clusters)
    labs, inv = np.unique(c, return_inverse=True); rng = np.random.default_rng(seed)
    idx = [np.nonzero(inv == i)[0] for i in range(len(labs))]
    pt = stat(v); out = np.empty(n)
    for b in range(n):
        pick = rng.integers(0, len(labs), len(labs))
        out[b] = stat(v[np.concatenate([idx[i] for i in pick])])
    return pt, *np.nanpercentile(out, [2.5, 97.5])

def wide_ci(values, by_inc, by_fam, stat=np.mean, n=2000, seed=0):
    """Point estimate and the wider of the two cluster-bootstrap CIs (by incumbent, by family)."""
    p1, l1, h1 = cluster_boot(values, by_inc, stat, n, seed); p2, l2, h2 = cluster_boot(values, by_fam, stat, n, seed + 1)
    return p1, min(l1, l2), max(h1, h2)

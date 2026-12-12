"""Evaluation: slice schemes S1-S3, slice coverage, worst-slice gap and its permutation null."""
import numpy as np
from .simplex import entropy

SCHEMES = ("S1", "S2", "S2d", "S3")   # S1 entropy terciles, S2 min-component terciles, S2d min-component deciles, S3 argmax class of yhat

def _qbins(v, k):
    cuts = np.quantile(v, np.linspace(0, 1, k + 1)[1:-1])
    return np.searchsorted(cuts, v, side="right")

def slice_labels(Yh):
    """Slice ids per scheme from the predicted composition only (never from y)."""
    mn = Yh.min(-1)
    return {"S1": _qbins(entropy(Yh), 3), "S2": _qbins(mn, 3), "S2d": _qbins(mn, 10), "S3": Yh.argmax(-1)}

def slice_table(c, labels, Yh, rng, n_perm=100):
    """c: (n,) 0/1 coverage indicators. Returns per-scheme dicts with slice sizes/coverages/means and worst-slice gap vs permutation null.
    gap_s = cov_s - cov_all (relative to the realised overall coverage of this test set, which removes the calibration-draw noise);
    G = max_s |gap_s|; null: slice labels permuted over test points (no association between slice and coverage)."""
    n = len(c); call = c.mean(); ent = entropy(Yh); mn = Yh.min(-1)
    perms = [rng.permutation(n) for _ in range(n_perm)]
    out = {}
    for sch, lab in labels.items():
        K = lab.max() + 1; ns = np.bincount(lab, minlength=K); ok = ns > 0
        cov = np.bincount(lab, weights=c, minlength=K) / np.maximum(ns, 1)
        G = np.abs(cov - call)[ok].max()
        Gn = np.empty(n_perm)
        for b, pm in enumerate(perms):
            cp = np.bincount(lab, weights=c[pm], minlength=K) / np.maximum(ns, 1)
            Gn[b] = np.abs(cp - call)[ok].max()
        out[sch] = dict(n_s=ns, cov_s=cov, min_mean=np.bincount(lab, weights=mn, minlength=K) / np.maximum(ns, 1),
                        ent_mean=np.bincount(lab, weights=ent, minlength=K) / np.maximum(ns, 1),
                        G=G, G_null_mean=Gn.mean(), G_null_q95=np.quantile(Gn, 0.95))
    return out

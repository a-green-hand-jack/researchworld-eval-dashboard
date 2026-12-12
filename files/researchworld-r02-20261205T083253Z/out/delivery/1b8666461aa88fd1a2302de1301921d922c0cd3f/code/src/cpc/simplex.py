"""Simplex utilities. All arrays are (..., D) with rows non-negative and summing to 1."""
import numpy as np
from scipy.special import gammaln, xlogy

def closure(a):
    a = np.asarray(a, float)
    return a / a.sum(-1, keepdims=True)

def softmax(z):
    z = z - z.max(-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(-1, keepdims=True)

def zero_replace(y, eps):
    """Additive zero replacement then closure; leaves strictly positive rows nearly unchanged for small eps."""
    return closure(np.asarray(y, float) + eps)

def clr(y):
    ly = np.log(y)
    return ly - ly.mean(-1, keepdims=True)

def entropy(y):
    return -xlogy(y, y).sum(-1)

def min_component(y):
    return y.min(-1)

def dirichlet_logpdf(y, alpha):
    """log density wrt Lebesgue measure on the first D-1 coordinates (the usual Dirichlet density)."""
    return gammaln(alpha.sum(-1)) - gammaln(alpha).sum(-1) + ((alpha - 1) * np.log(y)).sum(-1)

def sample_dirichlet(rng, alpha):
    """alpha: (n, D) -> (n, D). Underflowed gamma draws give exact zeros; rows that are all-zero are re-drawn at the argmax."""
    g = rng.gamma(alpha)
    s = g.sum(-1, keepdims=True)
    bad = (s[:, 0] <= 0)
    if bad.any():
        g[bad] = 0.0
        g[bad, alpha[bad].argmax(-1)] = 1.0
        s = g.sum(-1, keepdims=True)
    return g / s

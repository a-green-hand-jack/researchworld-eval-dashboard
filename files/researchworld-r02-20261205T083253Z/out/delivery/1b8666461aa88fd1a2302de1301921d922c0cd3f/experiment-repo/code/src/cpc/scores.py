"""Nonconformity scores s(y, yhat) on the simplex, broadcasting over leading axes: y (..., D), yhat (..., D) -> (...)."""
import numpy as np
from scipy.special import xlogy
from .simplex import zero_replace, clr

def l2(y, yh, **kw):
    return np.sqrt(((y - yh) ** 2).sum(-1))

def tv(y, yh, **kw):          # total variation = L1/2
    return 0.5 * np.abs(y - yh).sum(-1)

def hellinger(y, yh, **kw):   # Hellinger distance in [0,1]
    return np.sqrt(0.5 * ((np.sqrt(y) - np.sqrt(yh)) ** 2).sum(-1))

def kl(y, yh, **kw):          # KL(y || yhat): zeros in y need no replacement; yhat must be > 0
    return (xlogy(y, y) - xlogy(y, yh)).sum(-1)

def rkl(y, yh, eps=1e-3, **kw):   # KL(yhat || y): needs zero replacement of y
    ye = zero_replace(y, eps)
    return (xlogy(yh, yh) - yh * np.log(ye)).sum(-1)

def aitchison(y, yh, eps=1e-3, **kw):   # ||clr(y) - clr(yhat)||_2 ; zero replacement of both for safety
    return np.sqrt(((clr(zero_replace(y, eps)) - clr(zero_replace(yh, eps))) ** 2).sum(-1))

SCORES = {"L2": l2, "TV": tv, "Hel": hellinger, "KL": kl, "rKL": rkl, "Ait": aitchison}

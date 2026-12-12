"""Exact Shapley values from a fully tabulated value function (d <= ~14)."""
import numpy as np
from scipy.special import comb


def shapley_from_table(T, d):
    """T: (..., 2^d) values v(S) indexed by bitmask S (bit i = feature i present).
    Returns (..., d) exact Shapley values."""
    S = np.arange(2 ** d)
    size = ((S[:, None] >> np.arange(d)) & 1).sum(1)
    w = 1.0 / (d * comb(d - 1, np.minimum(size, d - 1)))  # weight of S (i not in S): |S|!(d-|S|-1)!/d! = 1/(d*C(d-1,|S|))
    out = np.zeros(T.shape[:-1] + (d,))
    for i in range(d):
        without = S[((S >> i) & 1) == 0]
        out[..., i] = ((T[..., without | (1 << i)] - T[..., without]) * w[without]).sum(-1)
    return out


def mask_to_index(masks):
    d = masks.shape[1]
    return masks.astype(np.int64) @ (1 << np.arange(d, dtype=np.int64))

"""Pre-declared decision rules as functions (tested in tests/test_rules.py)."""
import numpy as np


def first_k(ks, y, thr):
    """k*_eps: smallest k on the grid with error <= thr; nan if never reached (a finding, not an error)."""
    ks = np.asarray(ks, float); y = np.asarray(y, float)
    ok = np.where(y <= thr)[0]
    return float(ks[ok[0]]) if len(ok) else np.nan


def kstar_threshold(floor, eps):
    return (1 + eps) * floor

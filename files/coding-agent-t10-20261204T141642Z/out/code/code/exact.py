"""Thin Python bindings for the C++17 interval engine."""
import ctypes as ct
from pathlib import Path

import numpy as np

lib = ct.CDLL(str(Path(__file__).resolve().parent / 'intervals.so'))
ptr = np.ctypeslib.ndpointer(dtype=np.int32, flags='C_CONTIGUOUS')
fptr = np.ctypeslib.ndpointer(dtype=np.float64, flags='C_CONTIGUOUS')
for name, args, ret in [
    ('hg_new', [ct.c_int]*2, ct.c_void_p),
    ('hg_delete', [ct.c_void_p], None),
    ('hg_intervals', [ct.c_void_p, ct.c_int, ct.c_double, ptr], None),
    ('engine_new', [ct.c_int]*4, ct.c_void_p),
    ('engine_delete', [ct.c_void_p], None),
    ('engine_intervals', [ct.c_void_p, ct.c_int, ptr, ptr, ct.c_double, ct.c_double], None),
    ('bet_intervals', [ct.c_int, ct.c_int, ct.c_int, fptr, ct.c_double, fptr], None),
]:
    f = getattr(lib, name)
    f.argtypes, f.restype = args, ret


def unstrat(M, n, alpha=.05):
    """Return intervals in integer totals for x=0,...,n."""
    if not (0 <= n <= M and 0 < alpha < 1):
        raise ValueError('invalid M, n or alpha')
    handle = lib.hg_new(M, n)
    try:
        out = np.empty((n+1, 2), dtype=np.int32)
        lib.hg_intervals(handle, n+1, alpha/2, out)
        return out
    finally:
        lib.hg_delete(handle)


def strat(M0, M1, n0, n1, counts, alpha=.05, gamma=.005):
    """Integer totals, with columns localized, unrestricted, and Sidak."""
    x = np.ascontiguousarray(counts, dtype=np.int32)
    if (x.ndim != 2 or x.shape[1] != 2 or not 0 <= n0 <= M0
            or not 0 <= n1 <= M1 or not 0 <= gamma < alpha < 1
            or np.any(x < 0) or np.any(x > [n0, n1])):
        raise ValueError('invalid counts, sizes or test levels')
    h = lib.engine_new(M0, M1, n0, n1)
    try:
        out = np.empty((len(x), 3, 2), dtype=np.int32)
        lib.engine_intervals(h, len(x), x, out, alpha, gamma)
        return out
    finally:
        lib.engine_delete(h)


def bet(M, z, alpha=.05):
    """Betting CS at the last draw, for ordered observations bounded by [0,1]."""
    z = np.ascontiguousarray(z, dtype=np.float64)
    if z.ndim != 2 or not 0 < z.shape[1] <= M or not 0 < alpha < 1 or not np.all((0<=z)&(z<=1)):
        raise ValueError('invalid inputs to betting interval')
    out = np.empty((len(z), 2))
    lib.bet_intervals(M, z.shape[1], len(z), z, alpha, out)
    return out

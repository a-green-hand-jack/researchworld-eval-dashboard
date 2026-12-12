"""Exhaustive exact minimum k* for tiny instances (enumerate op-count vectors of total k = 1, 2, ...)."""
import itertools
import numpy as np
from . import bt, search


def compositions(total, parts):
    if parts == 1:
        yield (total,)
        return
    for i in range(total + 1):
        for rest in compositions(total - i, parts - 1):
            yield (i,) + rest


def exact_k(d, counts0, t, c, arm, kmax=30, ops=None):
    ops = ops or search.Ops(d, counts0, arm, c, t)
    has_tie = counts0[:, 1].sum() > 0
    keep = np.arange(ops.n)
    cap = ops.capacity(np.zeros(ops.n))
    keep = np.array([o for o in keep if cap[o] > 0])
    b0, _ = bt.fit(d, counts0)
    for k in range(1, kmax + 1):
        for comp in compositions(k, len(keep)):
            am = np.zeros(ops.n)
            ok = True
            for o, a in zip(keep, comp):
                if a:
                    am[o] = a
            if np.any(ops.capacity(am)[keep] < 0):
                continue
            b, _ = bt.fit(d, ops.apply(counts0, am), b0)
            if b[t] - b[c] < -search.EPS:
                return k
    return None

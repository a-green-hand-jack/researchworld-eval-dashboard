"""Cap-grid-independent mean/median inverse curves and maximal ordering intervals."""
import numpy as np

from .exact import high_first, solve_median

CATEGORIES = ('mean_only', 'median_only', 'mean_fewer', 'median_fewer', 'finite_tie', 'both_unreachable')


def label(a, b, unreachable):
    if a == unreachable:
        return 'both_unreachable' if b == unreachable else 'median_only'
    if b == unreachable:
        return 'mean_only'
    return 'mean_fewer' if a < b else 'median_fewer' if a > b else 'finite_tie'


def inverse(board, i, q):
    """First successful cap at each budget; q+1 represents no feasible cap."""
    x = board.x[i]
    m = board.m
    d = board.threshold('mean', i) - x.sum() + 1
    a = np.full(m+1, q+1, dtype=np.int64)
    h = q - x[high_first(q-x)]
    complete = np.r_[0, np.cumsum(h)]
    if d <= 0:
        a[:] = 0
    else:
        for k in np.flatnonzero(complete >= d):
            # Piecewise-linear gains; integer bisection preserves strict ties.
            lo, hi = 0, q
            while hi - lo > 1:
                pivot = (hi + lo)//2
                if np.minimum(h[:k], pivot).sum() >= d:
                    hi = pivot
                else:
                    lo = pivot
            a[k] = hi
    t = board.threshold('median', i)
    b = np.full(m+1, q+1, dtype=np.int64)
    if m % 2:
        values = t//2 + 1 - x
        s = m//2 + 1 - np.count_nonzero(values <= 0)
        if s <= 0:
            b[:] = 0
        elif t < 2*q:
            b[s:] = np.sort(values[values > 0])[s-1]
    else:
        def k_med(delta):
            z = solve_median(x, np.minimum(q, x+delta), t).k
            return m+1 if z is None else z
        floor, ceil = k_med(0), k_med(q)
        b[floor:] = 0
        for k in range(ceil, floor):
            lo, hi = 0, q
            while hi-lo > 1:
                pivot = (hi+lo)//2
                if k_med(pivot) <= k:
                    hi = pivot
                else:
                    lo = pivot
            b[k] = hi
    return a, b


def intervals(a, b, q):
    """All maximal closed lattice intervals of constant (category,K_mean,K_median)."""
    starts = np.unique(np.r_[0, a, b, q+1])
    out = []
    fail = len(a)
    for low, stop in zip(starts[:-1], starts[1:]):
        k = int(np.searchsorted(-a, -low, side='left'))
        l = int(np.searchsorted(-b, -low, side='left'))
        kind = label(k, l, fail)
        v = (kind, k if k != fail else None, l if l != fail else None)
        if out and out[-1][2:] == v:
            out[-1] = (out[-1][0], int(stop-1), *v)
        else:
            out.append((int(low), int(stop-1), *v))
    return out


def verify_inverse(board, i, q, a, b):
    # Replay witnesses at each transition and confirm previous lattice point
    # fails at the same breadth. q+1 means even the ceiling fails at that breadth.
    x = board.x[i]
    supports = {}
    for r, front in [('mean', a), ('median', b)]:
        assert np.all(np.diff(front) <= 0)
        for first in np.unique(front):
            at = np.flatnonzero(front == first)
            prev = max(0, min(q, first-1))
            new = board.solve(r, i, np.minimum(q, x + min(q, first)))
            if first > q:
                assert new.k is None or new.k > at[-1]
                supports[r, first] = (None, new.k, new.replay_margin)
            else:
                assert new.k == at[0]
                old = board.solve(r, i, np.minimum(q, x + prev))
                if first != 0:
                    assert old.k is None or old.k > at[-1]
                supports[r, first] = (new.support, old.k if first else None, new.replay_margin)
    return supports
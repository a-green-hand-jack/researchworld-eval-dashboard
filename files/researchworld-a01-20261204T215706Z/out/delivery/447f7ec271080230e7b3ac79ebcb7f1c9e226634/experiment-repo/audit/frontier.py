"""Exact continuous-cap inverse mean/median frontiers on fixed-point input rows.

Caps are real-valued. For sole-first, all nontrivial finite thresholds are open;
store a rational infimum, not a minimum nor a rounded sample grid point.
"""
from fractions import Fraction as F
from itertools import accumulate
import numpy as np

from .solvers import Board, subsets, twice_median


def mean_inverse(x, total, scale):
    delta = total - int(x.sum())
    if delta < 0:
        return [F(0)] * (len(x)+1)
    hs = sorted((scale - int(v) for v in x), reverse=True)
    out = [None]
    for k in range(1, len(x)+1):
        if sum(hs[:k]) <= delta:
            out.append(None)
            continue
        d = delta
        for n_unsat, h in zip(range(k, 0, -1), hs[k-1::-1], strict=True):
            if d <= n_unsat * h:
                out.append(F(d, n_unsat))
                break
            d -= h
        else:
            raise AssertionError('must reach the infimum before the last task saturates')
    return out


def median_inverse(x, total, scale):
    m = len(x)
    if int(twice_median(x)) > total:
        return [F(0)] * (m+1)
    if total == 2 * scale:
        return [None] * (m+1)
    if m % 2:
        assert total % 2 == 0
        t = total // 2
        close = sorted(t - int(v) for v in x if v <= t)
        s = m//2+1 - int(np.count_nonzero(x > t))
        return [None] * s + [F(close[s-1])] * (m+1-s)
    assert m <= 8, 'even continuous-cap inverse is implemented via subset enumeration'
    out = [None] * (m+1)
    hs = scale - x
    for s in subsets(m)[0][1:]:
        k = len(s)
        target = np.array(s, dtype=np.int64)
        active = np.zeros(m, dtype=bool)
        active[target] = True
        static = x[~active]
        # Every kink is a selected task's saturation, or its crossing of a
        # stationary score. Selected tasks cannot cross one another pre-ceiling.
        cross = static[:, None] - x[target]
        knots = np.unique(np.r_[0, scale, hs[target], cross[cross > 0]])
        endpoints = x + np.minimum(knots[:, None], hs) * active
        values = twice_median(endpoints)
        idx = int(np.searchsorted(values, total, 'right'))
        if idx == len(knots):
            continue
        a, b, f, g = map(int, (knots[idx-1], knots[idx], values[idx-1], values[idx]))
        threshold = a + F((total-f) * (b-a), g-f)
        if out[k] is None or threshold < out[k]:
            out[k] = threshold
    return list(accumulate(out, lambda a, b: b if a is None else a if b is None else min(a, b)))


def breadth(inverse, cap, already):
    if already:
        return 0
    return next((k for k, a in enumerate(inverse) if a is not None and cap > a), None)


def sign(km, kd):
    if km == kd:
        return 'joint_impossible' if km is None else 'finite_tie'
    if kd is None:
        return 'mean_only'
    if km is None:
        return 'median_only'
    return 'mean_fewer' if km < kd else 'median_fewer'


def intervals(im, it, limit):
    cuts = sorted({F(0), F(limit), *(v for v in im+it if v is not None and v <= limit)})
    out = []
    for a, b in zip([cuts[0]] + cuts[:-1], cuts, strict=True):
        probe = (a + b) / 2
        km = breadth(im, probe, im[0] == 0)
        kd = breadth(it, probe, it[0] == 0)
        out.append((a, b, sign(km, kd), km, kd))
    return out  # singleton [0,0], then intervals (a,b]


def as_pair(x):
    return None if x is None else [x.numerator, x.denominator]


def record(board, p, scale):
    x = board.x[p]
    im = mean_inverse(x, board.rival_score(p, 'mean'), scale)
    it = median_inverse(x, board.rival_score(p, 'median'), scale)
    full = intervals(im, it, scale)
    out = {
        'inverse': {'mean': [as_pair(z) for z in im], 'median': [as_pair(z) for z in it]},
        'intervals': [[as_pair(a), as_pair(b), kind, km, kd] for a, b, kind, km, kd in full],
    }
    # For each direction / range choose the longest witness interval, breaking
    # ties at the lowest cap. Rerun forward solvers at its rational midpoint.
    for domain, limit in [('main', scale//5), ('full', scale)]:
        chart = intervals(im, it, limit)
        witnesses = {}
        for kind in ['mean_only', 'median_only', 'mean_fewer', 'median_fewer']:
            found = [c for c in chart if c[2] == kind]
            if found:
                a, b, _, km, kd = max(found, key=lambda z: z[1] - z[0])
                delta = (a+b)/2
                den = delta.denominator
                rescaled = Board(board.x * den)
                y = np.minimum(scale*den, rescaled.x[p]+delta.numerator)
                case = rescaled.case(p, y)
                am, at = case.solve('mean'), case.solve('median')
                assert (am.k, at.k) == (km, kd)
                witnesses[kind] = {'cap': as_pair(delta), 'cap_points': float(delta / scale * 100),
                                   'mean': am.record(), 'median': at.record()}
        out[domain] = witnesses
    return out

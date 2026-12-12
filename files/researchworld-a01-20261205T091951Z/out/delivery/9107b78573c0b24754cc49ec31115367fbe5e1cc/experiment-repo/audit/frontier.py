"""Exact bounded-score intervention frontiers and fixed-budget certificates.

Inverses return Fractions (unit cap), or None for a proved empty win set.
No tolerance participates in decisions.
"""
from bisect import bisect_left
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations
from math import lcm

ZERO, ONE = F(0), F(1)


def aggregate(x, rule, weights=None):
    if rule == 'mean':
        return sum(x, ZERO) / len(x) if weights is None else sum(a*w for a, w in zip(x, weights)) / sum(weights)
    s = sorted(x)
    m = len(s)
    if rule == 'median' and m % 2 == 0:
        return (s[m//2-1] + s[m//2]) / 2
    return s[rank(m, rule)-1]


def rank(m, rule):
    if rule in ('lower_median', 'median'):
        return (m+1)//2
    if rule == 'lower_quartile':
        return (m+3)//4
    raise ValueError(rule)


def capped(x, c, mode):
    if mode == 'absolute':
        return tuple(min(ONE, v+c) for v in x)
    if mode == 'headroom':
        return tuple(v+(1-v)*c for v in x)
    raise ValueError(mode)


def winning(a, b, strict=False):
    return a > b if strict else a >= b


def needed_mean(x, y, target, strict=False, weights=None):
    if weights is None:
        weights = (1,)*len(x)
    remain = target*sum(weights) - sum(a*w for a, w in zip(x, weights))
    if winning(0, remain, strict):
        return 0, ()
    idx = sorted(range(len(x)), key=lambda j: -(y[j]-x[j])*weights[j])
    tot = 0
    for n, j in enumerate(idx, 1):
        tot += (y[j]-x[j])*weights[j]
        if winning(tot, remain, strict):
            return n, tuple(idx[:n])
    return None, ()


def needed_order(x, y, target, r, strict=False):
    deficient = [j for j, v in enumerate(x) if not winning(v, target, strict)]
    n = max(0, len(deficient)-r+1)
    can = [j for j in deficient if winning(y[j], target, strict)]
    return (n, tuple(can[:n])) if len(can) >= n else (None, ())


def even_integer(x, y, total, strict=False, witness=False):
    """Min support for even median *2 >= total* on any common exact scale.

    For an upper pivotal endpoint b, fill upper crossings B and lower
    crossings A (threshold total-b), prioritizing their intersections.
    """
    p = len(x)//2
    best, subset = len(x)+1, ()
    candidates = sorted(set(x) | set(y), reverse=True)
    for b in candidates:
        if not winning(2*b, total, strict):
            break
        a = total-b
        lower_pool, upper_pool, both = [], [], []
        need_lo, need_hi = p+1, p
        for j, (v, w) in enumerate(zip(x, y)):
            if winning(v, a, strict):
                need_lo -= 1
                if v >= b:
                    need_hi -= 1
                elif w >= b:
                    upper_pool.append(j)
            elif winning(w, a, strict):
                lower_pool.append(j)
                if w >= b:  # b>a in strict mode; b>=a otherwise
                    both.append(j)
        need_lo, need_hi = max(0, need_lo), max(0, need_hi)
        if len(lower_pool) < need_lo or len(upper_pool)+len(both) < need_hi:
            continue
        n_both = min(need_hi, len(both))
        n = need_hi + max(0, need_lo-n_both)
        if n >= best:
            continue
        best = n
        if witness:
            chosen = both[:n_both] + upper_pool[:need_hi-n_both]
            chosen += [j for j in lower_pool if j not in chosen][:n-need_hi]
            subset = tuple(chosen)
        if not n:
            break
    return (None, ()) if best > len(x) else (best, subset)


def even_comonotone(x, y, total):
    """Non-strict count oracle when x,y both sorted in the same task order.

    Each joint pool is a prefix/suffix intersection in that order. Used
    only during inversion for the two continuous cap maps.
    """
    m = len(x)
    p = m//2
    best = m+1
    # Reusing duplicate upper pivots is harmless; set iteration order does
    # not affect the minimum support (no witness is produced here).
    for b in set(x) | set(y):
        if 2*b < total:
            continue
        a = total-b
        xa, xb = bisect_left(x,a), bisect_left(x,b)
        ya, yb = bisect_left(y,a), bisect_left(y,b)
        r, s = max(0, xa-p+1), max(0, xb-p)
        if xa-ya >= r and xb-yb >= s:
            best = min(best, s+max(0,r-min(s,max(0,xa-yb))))
    return best


def exact_common(v):
    d = lcm(*(F(a).denominator for a in v))
    return d, tuple(int(a*d) for a in v)


def needed(x, y, target, rule, strict=False, weights=None):
    if rule == 'mean':
        return needed_mean(x, y, target, strict, weights)
    if rule == 'median' and len(x)%2 == 0:
        _, v = exact_common((*x, *y, 2*target))
        m = len(x)
        return even_integer(v[:m], v[m:-1], v[-1], strict, witness=True)
    return needed_order(x, y, target, rank(len(x), rule), strict)


def inverse_mean(x, target, mode='absolute', weights=None):
    m = len(x)
    w = (1,)*m if weights is None else weights
    d = target*sum(w) - sum(a*b for a, b in zip(x, w))
    if d <= 0:
        return [ZERO]*(m+1)
    if target > 1:
        return [None]*(m+1)
    if mode == 'headroom':
        out, s = [None], ZERO
        for h in sorted(((1-a)*b for a, b in zip(x, w)), reverse=True):
            s += h
            out.append(d/s if s >= d else None)
        return out
    if weights is not None and len(set(w)) > 1:
        return inverse_weighted_absolute(x, d, w)
    d /= w[0]
    out, s = [None], ZERO
    h = sorted((1-a for a in x), reverse=True)
    for k, hh in enumerate(h, 1):
        s += hh
        if s < d:
            out.append(None)
            continue
        remain = d
        for i in range(k, 0, -1):
            c = remain/i
            if c <= h[i-1]:
                out.append(c)
                break
            remain -= h[i-1]
        else:
            raise AssertionError('water fill failed')
    return out


def inverse_weighted_absolute(x, deficit, weights):
    """Exact piecewise inversion over all weighted-gain breakpoints."""
    h = tuple(1-a for a in x)
    m = len(x)
    # A weighted possible gain is min(w_j h_j, w_j c). Ordering can change
    # only at its own saturation or where a flat segment crosses a rising one.
    roots = {ZERO, ONE, *h}
    for i, (wi, hi) in enumerate(zip(weights, h)):
        for j, (wj, hj) in enumerate(zip(weights, h)):
            if i != j:
                c = wi*hi/wj
                if hi <= c <= hj:
                    roots.add(c)
    roots = sorted(roots)

    @lru_cache(None)
    def sums_at(i):
        c = roots[i]
        s = ZERO
        out = [ZERO]
        for g in sorted((w*min(a,c) for w,a in zip(weights,h)), reverse=True):
            s += g
            out.append(s)
        return out

    out = [None]
    for k in range(1, m+1):
        if sums_at(len(roots)-1)[k] < deficit:
            out.append(None)
            continue
        hi = first_true(len(roots), lambda i: sums_at(i)[k] >= deficit)
        lo = hi-1
        y0, y1 = sums_at(lo)[k], sums_at(hi)[k]
        out.append(roots[lo]+(deficit-y0)*(roots[hi]-roots[lo])/(y1-y0))
    return out


def first_true(n, pred):
    lo, hi = -1, n
    while hi-lo > 1:
        mid = (hi+lo)//2
        if pred(mid):
            hi = mid
        else:
            lo = mid
    return hi


def inverse_order(x, target, r, mode='absolute'):
    m = len(x)
    if target > 1:
        return [None]*(m+1)
    deficient = sorted((target-v, v) for v in x if v < target)
    k = max(0, len(deficient)-r+1)
    if k == 0:
        return [ZERO]*(m+1)
    delta, start = deficient[k-1]
    c = delta if mode == 'absolute' else delta/(1-start)
    return [None]*k + [c]*(m+1-k)


def even_abs(x, target):
    """Find the first exact crossing on each width's continuous cap axis.

    Work on an exact common scale where endpoint-pair roots are integral:
    double all endpoint coordinates, while total on the original scale is
    integral. A positive first hit is a positive-slope root of a midpoint
    pair; if a winning subset had a flat median just before it, it would
    already have hit. Distinct task coordinates are required in the pair.
    """
    d, vals = exact_common((*x, target))
    m = len(x)
    u, total = tuple(sorted(2*v for v in vals[:-1])), 4*vals[-1]
    ceiling = 2*d
    roots = {0, ceiling}
    for a, b in combinations(u, 2):
        c = (total-a-b)//2  # both midpoints rising
        if 0 <= c <= ceiling-max(a,b):
            roots.add(c)
        for a0, b0 in ((a,b), (b,a)):
            c = total-a0-b0  # a0 rising, b0 unchanged
            if 0 <= c <= ceiling-a0:
                roots.add(c)
            c = total-a0-ceiling  # a0 rising, b0 saturated
            if ceiling-b0 <= c <= ceiling-a0:
                roots.add(c)
    roots = sorted(roots)

    @lru_cache(None)
    def min_width(i):
        c = roots[i]
        return even_comonotone(u, tuple(min(ceiling,v+c) for v in u), total)

    last = min_width(len(roots)-1)
    return [None if k < last else F(roots[first_true(len(roots), lambda i: min_width(i) <= k)], ceiling)
            for k in range(m+1)]


def even_headroom(x, target):
    x = tuple(sorted(x))
    m = len(x)
    total = 2*target
    roots = {ZERO, ONE}
    for a, b in combinations(x, 2):
        for slope in {1-a, 1-b, 2-a-b}:
            if slope > 0:
                c = (total-a-b)/slope
                if 0 <= c <= 1:
                    roots.add(c)
    roots = sorted(roots)

    @lru_cache(None)
    def min_width(i):
        return even_comonotone(x, capped(x, roots[i], 'headroom'), total)

    last = min_width(len(roots)-1)
    return [None if k < last else roots[first_true(len(roots), lambda i: min_width(i) <= k)] for k in range(m+1)]


def inverse(x, target, rule, mode='absolute', weights=None):
    if rule == 'mean':
        return inverse_mean(x, target, mode, weights)
    m = len(x)
    if rule == 'median' and m%2 == 0:
        if aggregate(x, rule) >= target:
            return [ZERO]*(m+1)
        if target > 1:
            return [None]*(m+1)
        return even_abs(x, target) if mode == 'absolute' else even_headroom(x, target)
    return inverse_order(x, target, rank(m, rule), mode)


def compare(mean, median):
    """Closed frontiers, open upper end unless the loser is infeasible."""
    dirs = {'mean': [], 'median': []}
    for k, (a,b) in enumerate(zip(mean, median)):
        for name, low, high in (('mean',a,b), ('median',b,a)):
            if low is not None and (high is None or low < high):
                dirs[name].append((k, low, high))
    da, db = bool(dirs['mean']), bool(dirs['median'])
    category = ('reversal' if da and db else 'mean_only' if da else 'median_only' if db else
                'both_empty' if mean[-1] is None else 'equal_nonempty')
    status = {}
    for side, v in dirs.items():
        widths = [(ONE if h is None else h)-lo for _,lo,h in v]
        width = max(widths, default=None)
        status[side] = dict(max_width=width, max_width_k=next((row[0] for row,w in zip(v,widths) if w==width), None),
                            thin=width is not None and 0 < width <= F(1,1000),
                            singleton_only=width==0, has_singleton=any(w==0 for w in widths),
                            intervals=v)
    return category, status


def replay(x, y, idx, rule, weights=None):
    assert len(set(idx)) == len(idx)
    s = set(idx)
    return aggregate(tuple(b if j in s else a for j,(a,b) in enumerate(zip(x,y))), rule, weights)


def check_boundary(x, threshold, rule, costs, mode='absolute', weights=None):
    """Replay a feasible witness at each distinct boundary (and check monotonicity).

    Independent full-case checks at the exact left limits for six tasks
    additionally live in validate.py.
    """
    m = len(x)
    assert len(costs) == m+1
    last = None
    for k,c in enumerate(costs):
        if last is not None:
            assert c is not None and c <= last
        if c is not None and c != last:
            y = capped(x,c,mode)
            n, idx = needed(x,y,threshold,rule,weights=weights)
            assert n is not None and n <= k and len(idx)==n and replay(x,y,idx,rule,weights) >= threshold
        last = c
    assert (costs[-1] is None) == (threshold > 1)

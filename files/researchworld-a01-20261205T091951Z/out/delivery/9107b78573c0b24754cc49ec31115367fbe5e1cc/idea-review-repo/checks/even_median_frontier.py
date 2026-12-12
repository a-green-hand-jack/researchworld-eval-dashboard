"""Independent, exact-arithmetic design check, not leaderboard evidence.

Compare a finite-candidate inverse using the Brief's counting oracle with
an exhaustive subset inverse using each subset's score-order breakpoints.
"""
from fractions import Fraction as F
from itertools import combinations, product
from operator import ge, gt
from random import Random

ZERO, ONE = F(0), F(1)


def lines(x, changed, proportional):
    if not changed:
        return [(ZERO, ONE, x, ZERO)]
    if proportional:
        return [(ZERO, ONE, x, ONE - x)]
    return [(ZERO, ONE - x, x, ONE), (ONE - x, ONE, ONE, ZERO)]


def roots(left, right, threshold, direction):
    for (lo, hi, x, dx), (l2, h2, y, dy) in product(left, right):
        slope = dx + direction * dy
        if slope:
            c = (threshold - x - direction * y) / slope
            if max(lo, l2) <= c <= min(hi, h2):
                yield c


def value(segments, c):
    return next(a + b * c for lo, hi, a, b in segments if lo <= c <= hi)


def counting(x, y, T, strict=False):
    p = len(x) // 2
    best = len(x) + 1
    cmp = gt if strict else ge
    for b in set(x + y):
        if not cmp(b, T):
            continue
        a = 2 * T - b
        R = max(0, p + 1 - sum(cmp(v, a) for v in x))
        S = max(0, p - sum(v >= b for v in x))
        L = sum(not cmp(v, a) and cmp(w, a) for v, w in zip(x, y))
        H = sum(v < b <= w for v, w in zip(x, y))
        J = sum(not cmp(v, a) and b <= w for v, w in zip(x, y))
        if L >= R and H >= S:
            best = min(best, S + max(0, R - min(S, J)))
    return best


def candidate_inverse(x, T, proportional):
    ends = [lines(v, True, proportional) for v in x]
    either = [lines(v, False, proportional) + e for v, e in zip(x, ends)]
    caps = {ZERO, ONE}
    for left, right in combinations(either, 2):
        caps.update(roots(left, right, 2 * T, 1))
    theta = [None] * (len(x) + 1)
    for c in sorted(caps):
        k_min = counting(x, [value(seg, c) for seg in ends], T)
        for k in range(k_min, len(theta)):
            if theta[k] is None:
                theta[k] = c
    return theta


def subset_inverse(x, T, proportional):
    m = len(x)
    p = m // 2
    exact = [None] * (m + 1)
    for changed in product((False, True), repeat=m):
        segs = [lines(v, ch, proportional) for v, ch in zip(x, changed)]
        # This method partitions at saturation or when any two scores meet.
        caps = {lo for seg in segs for lo, _, _, _ in seg} | {ONE}
        for left, right in combinations(segs, 2):
            caps.update(roots(left, right, ZERO, -1))
        prev_c = prev_f = None
        for c in sorted(caps):
            scores = sorted(value(seg, c) for seg in segs)
            f = (scores[p - 1] + scores[p]) / 2
            if f >= T:
                at = c if prev_f is None else prev_c + (c - prev_c) * (T - prev_f) / (f - prev_f)
                k = sum(changed)
                for budget in range(k, m + 1):
                    if exact[budget] is None or at < exact[budget]:
                        exact[budget] = at
                break
            prev_c, prev_f = c, f
    return exact


def min_supports_from_subsets(x, y, T):
    """Return the exact (shared-or-better, sole-first) minimum supports."""
    m = len(x)
    p = m // 2
    weak = strict = m + 1
    for changed in product((False, True), repeat=m):
        scores = sorted(w if ch else v for v, w, ch in zip(x, y, changed))
        f = (scores[p - 1] + scores[p]) / 2
        if f >= T:
            weak = min(weak, sum(changed))
        if f > T:
            strict = min(strict, sum(changed))
    return weak, strict


if __name__ == "__main__":
    rng = Random(25017)
    ncheck = cut_checks = 0
    for proportional, m in product((False, True), (2, 4, 6)):
        for _ in range(55):
            x = [F(rng.randrange(11), 10) for _ in range(m)]
            T = F(rng.randrange(-1, 23), 20)
            observed = candidate_inverse(x, T, proportional)
            expected = subset_inverse(x, T, proportional)
            assert observed == expected, (x, T, proportional, observed, expected)
            ncheck += 1
            for cap in {ZERO, ONE, F(1, 50), F(1, 20), F(1, 10), F(1, 5)} | (set(expected) - {None}):
                y = [value(lines(v, True, proportional), cap) for v in x]
                counted = counting(x, y, T), counting(x, y, T, strict=True)
                exhaust = min_supports_from_subsets(x, y, T)
                assert counted == exhaust, (x, T, cap, proportional, counted, exhaust)
                cut_checks += 1
    print(f"Independent exact checks passed: {ncheck} inverse and {cut_checks} fixed-cap synthetic design cases.")

#!/usr/bin/env python3
"""Exact arithmetic check of conditional and marginal width costs in method.md."""
from fractions import Fraction
from itertools import product
from math import comb

ALPHA = Fraction(1, 20)
M0, M1, N = 2, 11, 6
KS = tuple(product(range(M0 + 1), range(M1 + 1)))


def hypergeom(M, K, n, x):
    if not 0 <= x <= K or not 0 <= n - x <= M - K:
        return Fraction(0)
    return Fraction(comb(K, x) * comb(M - K, n - x), comb(M, n))


def audit_pmf(k, m, x):
    return hypergeom(M0, k[0], m[0], x[0]) * hypergeom(M1, k[1], m[1], x[1])


def centered_pvalue(k, m, obs):
    if audit_pmf(k, m, obs) == 0:
        return Fraction(0)
    m0, m1 = m
    if m0 == 0:
        weights, center = (0, M1), m1 * k[1]
    elif m1 == 0:
        weights, center = (M0, 0), m0 * k[0]
    else:
        weights, center = (M0 * m1, M1 * m0), m0 * m1 * sum(k)

    def distance(x):
        return abs(weights[0] * x[0] + weights[1] * x[1] - center)

    return sum(audit_pmf(k, m, x)
               for x in product(range(m0 + 1), range(m1 + 1))
               if distance(x) >= distance(obs))


def forced_and_centered_totals(m, obs):
    star = (0, m[1])
    qstar = [max(audit_pmf(k, m, star) for k in KS if sum(k) == t)
             for t in range(M0 + M1 + 1)]
    forced, accepted = set(), set()
    for k in KS:
        t = sum(k)
        risk_already_spent = audit_pmf(k, m, star) if qstar[t] <= ALPHA else 0
        if audit_pmf(k, m, obs) + risk_already_spent > ALPHA:
            forced.add(t)
        if centered_pvalue(k, m, obs) > ALPHA:
            accepted.add(t)
    return forced, accepted


def main():
    m, obs = (2, 4), (0, 0)
    qstar6 = max(audit_pmf(k, m, (0, 4)) for k in KS if sum(k) == 6)
    p_dirty = audit_pmf((0, 6), m, obs)
    assert qstar6 == Fraction(15, 330) < ALPHA
    assert p_dirty == Fraction(5, 330) and p_dirty + qstar6 > ALPHA
    print(f"at t=6 and m={m}: clean mass={qstar6}, dirty mass={p_dirty}, sum={p_dirty + qstar6}")

    forced_counts, centered_counts, weights = [], [], []
    for m0 in range(M0 + 1):
        m = (m0, N - m0)
        forced, centered = forced_and_centered_totals(m, obs)
        assert min(forced) == min(centered) == 0
        forced_counts.append(max(forced))
        centered_counts.append(max(centered))
        weights.append(hypergeom(M0 + M1, M0, N, m0))
    assert forced_counts == [5, 4, 6]
    assert centered_counts == [5, 4, 5]
    assert weights == [Fraction(w, 1716) for w in [462, 924, 330]]
    floor = sum(w * f for w, f in zip(weights, forced_counts)) / (M0 + M1)
    ref = sum(w * c for w, c in zip(weights, centered_counts)) / (M0 + M1)
    assert floor == Fraction(121, 338) and ref == Fraction(58, 169)
    assert floor - ref == Fraction(330, 13 * 1716)
    print(f"m0=0,1,2: forced upper counts >= {forced_counts}; centered upper counts = {centered_counts}")
    print(f"SRSWOR mean width under all negatives: sharp-clean >= {floor}; centered = {ref}; "
          f"gap >= {floor - ref}")


if __name__ == "__main__":
    main()

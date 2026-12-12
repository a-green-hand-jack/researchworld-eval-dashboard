"""Development-only checks for the v1.1 rules. No data access or estimator."""
from fractions import Fraction
from math import inf

from scipy.stats import beta, binom


def count_bracket(h, g):
    lh, uh = h
    lg, ug = g
    return lh - ug, uh - lg


def material(h, g, n):
    left, right = count_bracket(h, g)
    k = n // 200
    if left > k:
        return 'human_larger'
    if right < -k:
        return 'gpt_larger'
    if left >= -k and right <= k:
        return 'small'
    return 'unresolved'


def next_probe(brackets, n, tried):
    if material(*brackets, n) != 'unresolved':
        return None
    cap, k = n // 10, n // 200
    bands, probes = [], []
    for stream, (lower, upper) in enumerate(brackets):
        head = min(cap, upper - 1)
        other_upper = brackets[1-stream][1]
        if lower <= other_upper + k <= head and (stream, other_upper+k) not in tried:
            probes.append((other_upper+k, stream))
        for a in range(lower, head+1):
            if (stream, a) in tried or (a != lower and (stream, a-1) not in tried):
                continue
            b = next((i-1 for i in range(a+1, head+1) if (stream, i) in tried), head)
            bands.append((-(b-a+1), stream, a, b))
    if probes:
        m, stream = min(probes)
        return stream, m
    if bands:
        _, stream, a, b = min(bands)
        return stream, (a+b)//2
    return None


def cp_extremes(d, u, n, alpha):
    assert 0 <= d <= d + u <= n
    possible = d+u
    lower = 0 if d == 0 else beta.ppf(alpha, d, n-d+1)
    upper = 1 if possible == n else beta.ppf(1-alpha, possible+1, n-possible)
    return lower, upper


def main():
    n, alpha = 1200, 0.01
    assert cp_extremes(42, 0, n, alpha)[1] < .05
    assert cp_extremes(41, 1, n, alpha)[1] < .05
    assert cp_extremes(42, 1, n, alpha)[1] >= .05
    assert cp_extremes(0, n, n, alpha) == (0, 1)
    assert 0 < cp_extremes(42, 1, n, alpha)[0] < cp_extremes(42, 1, n, alpha)[1] < 1
    print('One-sided CP alpha=.01; D=42 vs D+U=43:', cp_extremes(42, 0, n, alpha)[1], cp_extremes(42, 1, n, alpha)[1])
    print('Conservative MC power at true p=.025 if U never exceeds 0/5/10:',
          [float(binom.cdf(42-u, n, .025)) for u in (0, 5, 10)])

    for n in (199, 200, 799, 800, 1600, 1943):
        k = n // 200
        for diff in range(-15, 16):
            expected = 'human_larger' if Fraction(diff,n) > Fraction(1,200) else (
                'gpt_larger' if Fraction(diff,n) < -Fraction(1,200) else 'small')
            assert material((100+diff, 100+diff), (100, 100), n) == expected, (k, diff)
    n = 1600
    assert material((20, 23), (26, inf), n) == 'unresolved'
    assert next_probe(((20, 23), (26, inf)), n, set()) == (1, 31)
    assert material((20, 23), (32, inf), n) == 'gpt_larger'
    assert material((21, 29), (21, 29), n) == 'small'
    assert material((21, 29), (21, inf), n) == 'unresolved'
    assert next_probe(((21, 29), (21, 29)), n, set()) is None
    assert next_probe(((90, inf), (90, inf)), n, {(0, 125), (1, 125)}) == (0, 107)
    for wins, m, a in [(Fraction(9,2), 0, -2), (Fraction(9,2), 2, 0), (Fraction(9,2), 3, 1)]:
        assert Fraction(5, 2) - wins + m == a
    print('Integer-band, directed probe, right-censoring and exact two-entrant sign checks passed.')


if __name__ == '__main__':
    main()

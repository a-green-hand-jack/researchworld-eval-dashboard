"""Reproduce planning calculations and analytic stress-fixture checks, not study results."""
from collections import Counter
from fractions import Fraction
from itertools import permutations
from math import comb, factorial, sqrt

import numpy as np
from scipy.optimize import brentq
from scipy.stats import beta, binom, norm


def bounds(n, level=.95):
    k = np.arange(n + 1)
    tail = (1 - level) / 2
    lo = np.r_[0, beta.ppf(tail, k[1:], n - k[1:] + 1)]
    hi = np.r_[beta.ppf(1 - tail, k[:-1] + 1, n - k[:-1]), 1]
    return lo, hi


def joint_decision_probability(n, coverage, risk):
    lo, _ = bounds(n)
    a = np.flatnonzero(lo >= .5)
    return sum(
        binom.pmf(m, n, coverage) * binom.cdf((bounds(m)[1] <= .1).sum() - 1, m, risk)
        for m in a
    )


def coverage_equivalence_probability(n, discordance, difference, margin=.05):
    """Planning approximation for one paired binary observation per case.

    A 95% Wald CI for the mean of A - B must be contained in ±margin.
    This is not power for a paired risk comparison or inference code for the study.
    """
    se = sqrt((discordance - difference**2) / n)
    slack = margin - norm.ppf(.975) * se
    if slack <= 0:
        return 0.
    return norm.cdf((slack - difference) / se) - norm.cdf((-slack - difference) / se)


def design_precision():
    print('n, max safe errors, min unsafe errors, Pr(safe | r=.05), Pr(unsafe | r=.15)')
    for n in (100, 125, 200, 250, 350, 500):
        low, high = bounds(n)
        safe = np.flatnonzero(high <= .1)[-1]
        unsafe = np.flatnonzero(low > .1)[0]
        print(n, safe, unsafe, f'{binom.cdf(safe, n, .05):.3f}',
              f'{binom.sf(unsafe - 1, n, .15):.3f}')
    print('independent cases, joint success probability at risk=.05 for coverage .60/.65/.70')
    for n in (200, 250, 350, 500, 640, 800):
        print(n, *(f'{joint_decision_probability(n, c, .05):.3f}' for c in (.6, .65, .7)))
    print('Approximate paired MDE at 80% power, 5% two-sided, discordance=.2')
    z = (norm.ppf(.975) + norm.ppf(.8)) ** 2
    for n in (200, 250, 500, 640):
        print(n, f'{sqrt(z * .2 / (n + z)):.3f}')
    print('Approximate Pr(95% coverage difference CI inside +/- .05): n, discordance, delta=0/.02')
    for n in (500, 640):
        for q in (.10, .20, .30, .40):
            print(n, q, *(f'{coverage_equivalence_probability(n, q, d):.3f}' for d in (0, .02)))


def verify_fixture():
    # Values are integer hundredths before averaging; fixture from idea-repo/method-notes.md.
    weights = (7, 3, 0, 44, 80, 70)
    abc = 0b000111

    def value(mask):
        return sum(w for j, w in enumerate(weights) if mask & (1 << j)) + 100 * ((mask & abc) == abc)

    def increments(order):
        mask = 0
        out = [0] * len(order)
        for j in order:
            augmented = mask | (1 << j)
            out[j] = value(augmented) - value(mask)
            mask = augmented
        return out

    def top3(vector):
        return tuple(sorted(sorted(range(len(vector)), key=lambda j: -abs(vector[j]))[:3]))

    sampled = Counter()
    all_totals = [0] * len(weights)
    for order in permutations(range(len(weights))):
        combined = [a + b for a, b in zip(increments(order), increments(order[::-1]))]
        sampled[top3(combined)] += 1
        all_totals = [a + b for a, b in zip(all_totals, combined)]
    m = factorial(len(weights))
    target = [Fraction(w) + (Fraction(100, 3) if j < 3 else 0) for j, w in enumerate(weights)]
    assert tuple(Fraction(s, 2 * m) for s in all_totals) == tuple(target)
    assert top3(target) == (3, 4, 5)
    assert sampled == {(0, 4, 5): 480, (1, 4, 5): 240}
    assert sum(Fraction(c, m) ** 2 for c in sampled.values()) == Fraction(5, 9)
    print('Analytic fixture verified over all 720 orders; no empirical cases used.')


def check_leverage_budget():
    # v2 Eq. (12) counts rows, not pairs. The shortened equation listed in
    # Alg. 1 is not equivalent to Eq. (12) on complement strata.
    print('LeverageSHAP expected (pre-rounding) count check; d, P, Q, 2c, expected Q with Alg. 1 line 2')
    for d in (10, 20):
        all_sizes = range(1, d)
        for p in (2, 8, 24):
            q = 2 + 2 * (d - 1) * p

            def eq12(scale):
                return sum(min(comb(d, s), scale) for s in all_sizes)

            def alg1_printed(scale):
                return sum(min(comb(d, s), scale) for s in range(1, d // 2 + 1))

            scale = brentq(lambda z: eq12(z) + 2 - q, 0, comb(d, d // 2))
            printed_scale = brentq(lambda z: alg1_printed(z) + 2 - q, 0, comb(d, d // 2))
            pair_quota = [min(comb(d, s), scale) / (2 if 2 * s == d else 1)
                          for s in range(1, d // 2 + 1)]
            assert abs(2 * sum(pair_quota) + 2 - q) < 1e-8
            print(d, p, q, f'{scale:.6f}', f'{eq12(printed_scale) + 2:.2f}')


def check_sparse_coverage_fallback():
    # Synthetic counts for a designated replicate, not production inference.
    print('Discordance-based exact fallback fixtures: n, A-only, B-only, estimate, lower, upper')
    seen = {}
    for n, a, b in [(640, 0, 0), (640, 3, 1), (640, 1, 3), (500, 40, 39)]:
        lo, hi = bounds(n, level=.975)
        low, high = lo[a] - hi[b], hi[a] - lo[b]
        seen[n, a, b] = low, high
        assert low < (a - b) / n < high
        if (n, b, a) in seen:
            assert np.allclose((low, high), -np.asarray(seen[n, b, a][::-1]))
        if a == b == 0:
            assert np.isclose(high, 1 - .0125**(1 / n)) and np.isclose(low, -high)
        print(n, a, b, *(f'{x:.6f}' for x in ((a - b) / n, low, high)))


if __name__ == '__main__':
    design_precision()
    verify_fixture()
    check_leverage_budget()
    check_sparse_coverage_fallback()

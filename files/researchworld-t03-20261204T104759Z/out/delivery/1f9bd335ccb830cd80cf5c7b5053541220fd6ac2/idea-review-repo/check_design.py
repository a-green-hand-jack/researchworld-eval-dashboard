"""Reproduce planning calculations and analytic stress-fixture checks, not study results."""
from collections import Counter
from fractions import Fraction
from itertools import permutations
from math import factorial, sqrt

import numpy as np
from scipy.stats import beta, binom, norm


def bounds(n):
    k = np.arange(n + 1)
    lo = np.r_[0, beta.ppf(.025, k[1:], n - k[1:] + 1)]
    hi = np.r_[beta.ppf(.975, k[:-1] + 1, n - k[:-1]), 1]
    return lo, hi


def joint_decision_probability(n, coverage, risk):
    lo, _ = bounds(n)
    a = np.flatnonzero(lo >= .5)
    return sum(
        binom.pmf(m, n, coverage) * binom.cdf((bounds(m)[1] <= .1).sum() - 1, m, risk)
        for m in a
    )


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
    print('Approximate probability that paired 95% coverage-difference interval fits ±.05')
    print('Assumes truly equal marginal coverage and discordance .10/.15/.20.')
    for n in (250, 500, 640, 850):
        p = [max(0, 2 * norm.cdf(.05 / sqrt(q / n) - norm.ppf(.975)) - 1) for q in (.1, .15, .2)]
        print(n, *(f'{value:.3f}' for value in p))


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


if __name__ == '__main__':
    design_precision()
    verify_fixture()

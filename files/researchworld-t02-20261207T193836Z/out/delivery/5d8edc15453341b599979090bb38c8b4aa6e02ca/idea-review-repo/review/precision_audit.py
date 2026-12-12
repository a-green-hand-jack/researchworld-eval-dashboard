#!/usr/bin/env python3
"""Planning arithmetic only: paired t intervals for hypothetical normal block effects."""

from math import sqrt

from scipy.integrate import quad
from scipy.stats import chi2, nct, norm, t

DELTA = 0.05
TAIL_ALPHA = 0.0125  # 97.5% two-sided interval, for each of two contrasts


def design_at(n, sd):
    """Nominal half-width at S=sd and decision probabilities at true mean zero."""
    df = n - 1
    q = t.isf(TAIL_ALPHA, df)
    z = DELTA * sqrt(n) / sd
    # Upper endpoint < delta iff a noncentral t statistic is < -q.
    excludes_positive = nct.cdf(-q, df, -z)
    # Conditional on S, the two endpoints lie in (-delta,delta) iff
    # |sample mean| < delta - q*S/sqrt(n); (n-1)S^2/sd^2 is chi-square.
    equivalent = quad(
        lambda x: (2 * norm.cdf(z - q * sqrt(x / df)) - 1) * chi2.pdf(x, df),
        0,
        df * (z / q) ** 2,
    )[0]
    return q * sd / sqrt(n), excludes_positive, equivalent


def main():
    print('Normal paired planning at true mean zero; columns = half-width / P(exclude +delta) / P(equivalence)')
    for sd in (0.12, 0.18, 0.24):
        print(f'SD {sd:.2f}', end=': ')
        for n in (40, 96):
            vals = '/'.join(f'{x:.4f}' for x in design_at(n, sd))
            print(f'n={n}: {vals}', end='; ')
        for label, idx in (('exclude', 1), ('equivalence', 2)):
            n = next(n for n in range(10, 500) if design_at(n, sd)[idx] >= 0.80)
            print(f'80% {label}: n={n}', end='; ')
        print()
    print('All-zero bounded-mean sensitivity: one-tail CP bound on Pr(|D|>0)')
    for n in (40, 96):
        print(f'n={n}: {1 - TAIL_ALPHA ** (1/n):.4f}')


if __name__ == '__main__':
    main()

"""Exact existence check for a flag-only test at the strong primary anchor.

This is not a new empirical comparison. The witness is designed using the
known simulation alternative, independently of any realized audit outcomes.
No nonstandard dependencies. Run: python3 review/same_anchor_flags_check.py
"""
from fractions import Fraction as Q
from math import comb, factorial

M, N, CELLS = 20, 32_000, 400
CUTOFF, NOMINAL = Q(7, 20), Q(9, 10)
F_LEVELS = tuple(map(Q, ('.005', '.01', '.025', '.05')))
ALPHA, MISS = Q('.025'), Q('.025')
# Rows: count cutoff, sign, observed threshold, proposed population bound,
# nonnegative multiplier. A sign of -1 is a lower bound on the CDF.
ROWS = tuple((k, sign, Q(s), Q(q), Q(w)) for k, sign, s, q, w in (
    (1, +1, '.02924', '.03195', '1.714474'),
    (11, +1, '.25406', '.26077', '.138794'),
    (3, -1, '.09183', '.08750', '1.982233'),
    (13, -1, '.47423', '.46661', '.060241'),
))


def cdf(k, u):
    return sum(comb(M, j) * u**j * (1 - u)**(M - j) for j in range(k+1))


def bernstein_exponent(p, t):
    assert t > 0
    return N * t*t / (2 * (p*(1 - p) + t/3))


def assert_prob_below(exponent, upper):
    # Positive Taylor terms bound exp(exponent) from below, so the test
    # certifies exp(-exponent) < upper without floating log or exp.
    assert sum(exponent**j / factorial(j) for j in range(25)) > 1 / upper


def check():
    tails = [cdf(k, CUTOFF) for k in range(M)]
    flag_cuts = set()
    for delta in F_LEVELS:
        out = [k for k, f in enumerate(tails) if f <= delta]
        inside = [k for k, f in enumerate(tails) if f >= 1-delta]
        if out:
            flag_cuts.add(max(out))
        if inside:
            flag_cuts.add(min(inside))  # complement of the inside tally
    assert all(k in flag_cuts for k, *_ in ROWS)

    # Reject the population null when all sign*(Fhat(k)-s) <= 0.
    # Verify each false success probability at the null boundary q by
    # one-sided Bernstein and at any violating law by stochastic order.
    # Verify joint power at the designed alternative by a union bound.
    for k, sign, s, q, _ in ROWS:
        p = Q('.85') * cdf(k, Q('.70')) + Q('.15') * cdf(k, Q('.15'))
        assert_prob_below(bernstein_exponent(q, sign*(q-s)), ALPHA)
        assert_prob_below(bernstein_exponent(p, sign*(s-p)), MISS/len(ROWS))

    rhs = sum(w*sign*q for _, sign, _, q, w in ROWS)
    residuals = []
    for j in range(CELLS):
        c = int(Q(j, CELLS) >= CUTOFF)
        # Lower envelope of sign*F_u(k) on a closed cell hull.
        env = sum(w * sign * cdf(k, Q(j + (sign > 0), CELLS))
                  for k, sign, _, _, w in ROWS)
        residuals.append(c - env)
    ceiling = max(residuals) + rhs
    assert ceiling < NOMINAL
    print(f'Deployed flag totals recover CDF cuts {sorted(flag_cuts)}.')
    print(f'Flags-only dual bound: {float(ceiling):.9f} < .90.')
    print('Fixed test at m=20, n=32000: false-under <= .025 for any null mixing law;')
    print('analytic under-call probability >= .975 at the strong-margin alternative.')


if __name__ == '__main__':
    check()

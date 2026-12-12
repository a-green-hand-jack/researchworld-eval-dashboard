"""Exact-rational design check: a useful full-count vs flag contrast.

This does not run an audit simulation or implement the study baseline.
It verifies a candidate dual certificate on the known binary design law,
with a population-centered *enlarged* DKW band for power planning.
Run with Python 3, no third-party packages required.
"""
from fractions import Fraction as Q
from math import comb, factorial, log, sqrt

M = 20
N = 32000
CUTOFF = Q(7, 20)
NOMINAL = Q(9, 10)
PLANNED_DKW = ((Q(1, 20), Q(76, 5000)),    # primary 95% interval
               (Q(1, 40), Q(83, 5000)))    # same false-under bound as flags


def cdf(k: int, u: Q) -> Q:
    return sum(comb(M, i) * u**i * (1-u)**(M-i) for i in range(k+1))


def design_cdf(k: int) -> Q:
    return Q(85, 100) * cdf(k, Q(70, 100)) + Q(15, 100) * cdf(k, Q(15, 100))


def max_flag_gap() -> Q:
    return max(design_cdf(k) - (1 - (1 - cdf(k, CUTOFF)) * NOMINAL)
               for k in range(M))


def verify_outer_upper_bound(radius: Q) -> Q:
    # For each of the four nonzero dual multipliers: a <= constraint
    # on either the minimum of a CDF feature or the negative of its maximum.
    # An exploratory solver on the design band suggested these multipliers;
    # any nonnegative multipliers certify a bound, and all arithmetic below
    # verifies that bound independently of the solver.
    upper = ((1, Q(1346, 10000)), (9, Q(4445, 10000)))
    lower = ((5, Q(14891, 10000)), (14, Q(387, 10000)))
    rhs = sum(w * min(1, design_cdf(k) + radius) for k, w in upper)
    rhs -= sum(w * max(0, design_cdf(k) - radius) for k, w in lower)
    # The closed cell hulls are used for CDF envelopes. Cell membership is
    # binary because .35 is an edge, assigned to the covered cell on right.
    candidates = []
    for j in range(400):
        left, right = Q(j, 400), Q(j+1, 400)
        neg_objective = -int(left >= CUTOFF)
        a_lambda = sum(w * cdf(k, right) for k, w in upper)
        a_lambda -= sum(w * cdf(k, left) for k, w in lower)
        candidates.append(neg_objective + a_lambda)
    return rhs - min(candidates)


if __name__ == '__main__':
    gap = max_flag_gap()
    assert gap < 0
    print(f'Max flag-rate minus gate at tightest attainable δ: {float(gap):.8f}')
    for eta, radius in PLANNED_DKW:
        eps = sqrt(log(2 / eta) / (2 * N))
        ceiling = verify_outer_upper_bound(radius)
        # Positive Taylor terms give a rational lower bound on exp(x), hence
        # certify that the proposed radius exceeds twice DKW epsilon.
        x = 2 * N * (radius / 2)**2
        assert sum(x**i / factorial(i) for i in range(10)) > 2 / eta
        assert ceiling < NOMINAL
        print(f'η={float(eta):g}: DKW 2ε={2*eps:.8f}; envelope radius={float(radius):.8f}')
        print(f'Exact dual upper bound, rounded for display: {float(ceiling):.8f}')

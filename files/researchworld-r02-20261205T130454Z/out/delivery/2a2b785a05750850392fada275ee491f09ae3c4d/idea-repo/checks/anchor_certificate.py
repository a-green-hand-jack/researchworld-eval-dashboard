#!/usr/bin/env python3
"""Exact arithmetic check of the proposed fixed-rule audit anchor.

Deterministic design check, not an analysis of random audit data. The dual
weights were provided by the independent idea review in story-repo #2.
"""

from fractions import Fraction as Q
from functools import cache
from math import comb, factorial

M = 20
N = 32_000
CELLS = 400
CUTOFF = Q(7, 20)
NOMINAL = Q(9, 10)
FLAG_DELTAS = tuple(map(Q, (".005", ".01", ".025", ".05")))

# Upper CDF rows and negated lower CDF rows, with nonnegative multipliers.
DUAL = (
    (1, +1, Q(".1346")),
    (9, +1, Q(".4445")),
    (5, -1, Q("1.4891")),
    (14, -1, Q(".0387")),
)
FLAG_ONLY_DUAL = (
    (1, +1, Q("1.359914")),
    (11, +1, Q(".132474")),
    (3, -1, Q("1.836288")),
    (13, -1, Q(".060455")),
)


@cache
def cdf(k: int, p: Q) -> Q:
    return sum(comb(M, i) * p**i * (1 - p) ** (M - i) for i in range(k + 1))


def mixture_cdf(k: int) -> Q:
    return Q(17, 20) * cdf(k, Q(7, 10)) + Q(3, 20) * cdf(k, Q(3, 20))


def directional_flag_cdf_cuts() -> set[int]:
    """CDF entries recoverable exactly from the deployed directional flag totals."""
    cuts = set()
    tails = [cdf(k, CUTOFF) for k in range(M)]
    for delta in FLAG_DELTAS:
        out = [k for k, f in enumerate(tails) if f <= delta]
        inside = [k for k, f in enumerate(tails) if f >= 1 - delta]
        if out:
            cuts.add(max(out))
        if inside:
            cuts.add(min(inside))  # inside flag count is n minus this CDF count
    return cuts


def population_upper_bound(h: Q, dual=DUAL) -> Q:
    """Upper certificate for the LP using a population-centered band h."""
    assert (CUTOFF * CELLS).denominator == 1
    residuals = []
    for cell in range(CELLS):
        lo, hi = Q(cell, CELLS), Q(cell + 1, CELLS)
        covered = int(lo >= CUTOFF)  # cutoff belongs to the cell on its right
        # Binomial CDF decreases in p; bound each signed row from below.
        signed = sum(sign * w * cdf(k, hi if sign == 1 else lo) for k, sign, w in dual)
        residuals.append(covered - signed)
    # For feasible z, c'z <= max_j(c_j - (A'lambda)_j) + b'lambda.
    rhs = sum(w * (sign * mixture_cdf(k) + h) for k, sign, w in dual)
    return max(residuals) + rhs


def check_band(n: int, eta: Q, h: Q):
    # 2*DKW_radius < h iff exp(n*h*h/2) > 2/eta.
    # A finite rational Taylor sum is a lower bound on exp(x), x>0.
    x = n * h * h / 2
    assert sum(x**k / factorial(k) for k in range(25)) > 2 / eta


def check():
    # Check all proper count cutoffs, not merely the four deployed deltas.
    gaps = [1 - NOMINAL + NOMINAL * cdf(k, CUTOFF) - mixture_cdf(k) for k in range(M)]
    assert min(gaps) > 0
    print(f"All flag gaps positive; smallest at k={gaps.index(min(gaps))}: {float(min(gaps)):.10f}")
    for eta, h in [(Q(".05"), Q(".0152")), (Q(".025"), Q(".0166"))]:
        check_band(N, eta, h)
        upper = population_upper_bound(h)
        assert upper < NOMINAL
        print(f"eta={float(eta):.3f}, band h={float(h):.4f}, upper certificate={float(upper):.10f}")

    # At greater n, a different inversion can certify using the same totals.
    # This does not use unretained CDF features or claim an observed call rate.
    cuts = directional_flag_cdf_cuts()
    assert cuts == {1, 2, 3, 11, 12, 13}
    assert {k for k, _, _ in FLAG_ONLY_DUAL} <= cuts
    n_flags, eta_flags, h_flags = 160_000, Q(".025"), Q(".0085")
    check_band(n_flags, eta_flags, h_flags)
    upper = population_upper_bound(h_flags, FLAG_ONLY_DUAL)
    assert upper < NOMINAL
    print(f"Flag-derived CDF cuts {sorted(cuts)}, n={n_flags}, eta={float(eta_flags):.3f}, "
          f"band h={float(h_flags):.4f}, upper certificate={float(upper):.10f}")


if __name__ == "__main__":
    check()

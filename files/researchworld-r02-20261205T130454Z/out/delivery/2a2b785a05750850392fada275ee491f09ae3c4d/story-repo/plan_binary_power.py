#!/usr/bin/env python3
"""Deterministic planning checks for Outline.md; not simulated paper results."""

from fractions import Fraction as Q
from math import ceil, comb, log

from scipy.stats import binom

D = (0.005, 0.01, 0.025, 0.05)
C0 = 0.90
ETA = 0.05
E = ETA / (2 * len(D))
T = 0.35
DEPTHS = (20, 50, 100, 200, 400, 800, 1600)


def end_of_lower_tail(m, delta):
    """Largest count k with P_t(Z <= k) <= delta, or -1."""
    lo, hi = -1, m
    while hi - lo > 1:
        k = (hi + lo) // 2
        if binom.cdf(k, m, T) <= delta:
            lo = k
        else:
            hi = k
    return lo


def strict_rejection_count(n, g):
    """Smallest count j with P_g(J >= j) < E, or n+1."""
    lo, hi = 0, n + 1
    while hi - lo > 1:
        j = (hi + lo) // 2
        if binom.sf(j - 1, n, g) < E:
            hi = j
        else:
            lo = j
    return hi


def single_delta(m, n, minority, delta):
    k = end_of_lower_tail(m, delta)
    b = 0.85 * binom.cdf(k, m, 0.70) + 0.15 * binom.cdf(k, m, minority)
    g = 1 - (1 - delta) * C0
    j = strict_rejection_count(n, g)
    return float(b - g), float(binom.sf(j - 1, n, b))


def cdf_exact(m, k, p):
    return sum(comb(m, j) * p**j * (1-p)**(m-j) for j in range(k+1))


def shallow_gate():
    # At any threshold k usable by the directional flag, delta >= F_t(k).
    # Therefore b < .10 + .90 F_t(k) rules out a population crossing for
    # every delta, not merely the plotted grid; the box requires delta/2.
    gaps = []
    for k in range(20):
        b = Q(17, 20)*cdf_exact(20, k, Q(7, 10)) + Q(3, 20)*cdf_exact(20, k, Q(3, 20))
        g_min = Q(1, 10) + Q(9, 10)*cdf_exact(20, k, Q(7, 20))
        gaps.append(b - g_min)
    assert max(gaps) < 0
    return max(gaps)


def main():
    print(f"Planning only; eta={ETA}, per flag endpoint and grid point e={E}")
    print(f"Strong m=20: max b - [0.10+0.90 F_t(k)] = {float(shallow_gate()):.8f} < 0 (exact sign)")
    # The required halfwidth comes from the independent review's outer LP
    # certificate for a population-centered band (story-repo #2).
    print(f"Minimum n for 2 DKW halfwidth <= .0152: {ceil(2*log(2/ETA)/.0152**2)}")
    print("minority m n design max_gate_gap max_single_delta_power_lower_bound")
    for minority in (0.15, 0.30, 0.35):
        for m in DEPTHS:
            for design, n in (("fixed-n", 2000), ("B640k", 640000//m), ("B3200k", 3200000//m)):
                results = [single_delta(m, n, minority, d) for d in D]
                print(f"{minority:.2f} {m} {n} {design} {max(a for a, _ in results):.6f} {max(b for _, b in results):.6f}")


if __name__ == "__main__":
    main()

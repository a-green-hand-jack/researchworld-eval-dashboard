"""Analytic design calculations for the idea review, not paper evidence.

Run: python review/binary_power_check.py (requires NumPy and SciPy).
The fixed binary region is {U >= .35}; mixing masses are .85 and .15.
Only the below-nominal decision is checked; use the actual multiplicity
allocation instead of the illustrative e=.025 in the committed design.
"""
from fractions import Fraction
from math import comb

from scipy.stats import binom


def prox_coverage(k_min: int) -> Fraction:
    def tail(u: Fraction) -> Fraction:
        return sum(comb(20, k) * u**k * (1-u)**(20-k) for k in range(k_min, 21))
    return Fraction(85, 100) * tail(Fraction(7, 10)) + Fraction(15, 100) * tail(Fraction(3, 10))


def power(depth: int, budget: int, delta: float, minority_u: float = .30,
          e: float = .025) -> tuple[int, float, int, int, float]:
    n = budget // depth
    ks = [k for k in range(depth + 1) if binom.cdf(k, depth, .35) <= delta]
    cutoff = max(ks, default=-1)
    b = .85 * binom.cdf(cutoff, depth, .70) + .15 * binom.cdf(cutoff, depth, minority_u)
    b_null = 1 - .9 * (1 - delta)
    # lo(x,n;e) > b_null is equivalent to Pr_{b_null}(Bin(n,b_null)>=x) < e.
    # A value n+1 means the population call cannot occur at this item count.
    lo, hi = 0, n + 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if binom.sf(mid - 1, n, b_null) < e:
            hi = mid
        else:
            lo = mid
    return cutoff, b, n, hi, binom.sf(hi - 1, n, b)


if __name__ == '__main__':
    for k in [8, 7]:
        cover = prox_coverage(k)
        print(f'proxy k_min={k}: {cover} = {float(cover):.9f}')
    print('minority_u depth budget delta cutoff flag_rate n call_count call_probability')
    for u, depth, budget, d in [(.30, 100, 100000, .01), (.30, 400, 1000000, .01),
                               (.30, 1000, 1000000, .01), (.30, 1500, 1000000, .01),
                               (.15, 100, 100000, .01), (.30, 3000, 1000000, .01)]:
        cutoff, b, n, call_k, prob = power(depth, budget, d, u)
        print(f'{u:g} {depth} {budget} {d:g} {cutoff} {b:.7f} {n} {call_k} {prob:.7f}')

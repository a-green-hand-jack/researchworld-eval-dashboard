"""Check planning arithmetic, not study results. Python 3, NumPy and SciPy."""

import numpy as np
from scipy import __version__ as scipy_version
from scipy.stats import beta, binom, t


def minimum_budget(p: float, target: float = 0.05) -> int:
    return next(n for n in range(2000) if binom.cdf(8, n, p) <= target)


def continuous_split_risk(n: int, p: float, floor: float) -> tuple[float, float]:
    """P(C<floor) unconditionally and conditional on a finite cutoff.

    Conditional on calibration count m and proper fit, observe C = F(q) with
    continuous within-group score CDF F and an independent future outcome.
    A finite cutoff gives C ~ Beta(k, m+1-k); overflow gives C = 1.
    """
    m = np.arange(9, n + 1)
    k = (9 * (m + 1) + 9) // 10
    risk = float(np.dot(binom.pmf(m, n, p), beta.cdf(floor, k, m + 1 - k)))
    return risk, risk / binom.sf(8, n, p)


if __name__ == "__main__":
    m = np.arange(10001)
    assert np.array_equal((9 * (m + 1) + 9) // 10 > m, m <= 8)
    assert minimum_budget(0.03) == 478
    assert minimum_budget(0.20) == 69
    print(f"Planning calculation only (SciPy {scipy_version}, NumPy {np.__version__})")
    print("p       n  rank overflow   P(C<.85)   P(C<.85 | finite)")
    for p in (0.03, 0.20):
        for n in (99, 399, 1599):
            risk, finite_risk = continuous_split_risk(n, p, 0.85)
            print(f"{p:.2f} {n:5d} {binom.cdf(8,n,p):14.8g} {risk:10.6g} {finite_risk:17.6g}")
        n_min = minimum_budget(p)
        print(f"p={p:.2f}, crossing n={n_min}: {binom.cdf(8,n_min-1,p):.8f} -> {binom.cdf(8,n_min,p):.8f}")
    for half_width in (0.025, 0.050):
        cap = half_width * 16 / t.ppf(0.9875, 255)
        print(f"B=256 at 97.5%, half-width {half_width:.3f} needs s <= {cap:.6f}")

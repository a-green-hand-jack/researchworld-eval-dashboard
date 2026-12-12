#!/usr/bin/env python3
"""Independent planning calculations; no pilot or held-out data are read.

Clopper-Pearson examples assume independent, identically distributed case
anchors. The agreement calculation conditions on *m independent agreeing
case groups*, not m overlapping within-case pairs. The normal approximations
are precision scenarios, not inferential procedures or observed variances.
"""

from math import ceil, log, sqrt

from scipy.stats import beta, binom


def decision_cutoffs(n, target, alpha):
    """Return minimum count supporting p >= target and max refuting it."""
    support = next(
        (x for x in range(1, n + 1) if beta.ppf(alpha / 2, x, n - x + 1) >= target),
        n + 1,
    )
    refute = next(
        (x for x in range(n - 1, -1, -1) if beta.ppf(1 - alpha / 2, x + 1, n - x) < target),
        -1,
    )
    return support, refute


def main():
    print("C-ONE: n, support-count, refute-count, support power at .95/.98, refute at .80/.85")
    for n in (150, 200, 400):
        sup, ref = decision_cutoffs(n, 0.90, 0.05 / 8)
        print(n, sup, ref, *(f"{binom.sf(sup-1,n,p):.3f}" for p in (.95, .98)),
              *(f"{binom.cdf(ref,n,p):.3f}" for p in (.80, .85)))
    print("C-AGREE: per-cell confidence level, min m certifying risk <= .10 with zero observed wrong")
    for a in (.05, .05 / 5):
        print(f"{1-a:.3f}", ceil(log(a / 2) / log(.90)))
    print("C-AGREE (pointwise): m, zero-wrong upper, power to get upper <= .10 if risk=.05")
    for m in (20, 36, 100, 150, 300):
        max_wrong = max((x for x in range(m) if beta.ppf(.975, x + 1, m - x) <= .10), default=-1)
        print(m, f"{1-.025**(1/m):.3f}", f"{binom.cdf(max_wrong,m,.05):.3f}")
    print("C-METHOD: n, approximate 95% half-width at zero difference and 25%/50% case discordance")
    for n in (150, 200, 400):
        print(n, *(f"{1.96*sqrt(d/n):.3f}" for d in (.25, .50)))
    print("C-GAP: 40 case groups/stratum, independent-strata half-width at .20 vs .10",
          f"{1.96*sqrt((.20*.80+.10*.90)/40):.3f}")
    print("Fixed-panel seed-only Hoeffding simultaneous half-width, n=150, R=16, K=8",
          f"{sqrt(log(2*8/.05)/(2*150*16)):.3f}")


if __name__ == "__main__":
    main()

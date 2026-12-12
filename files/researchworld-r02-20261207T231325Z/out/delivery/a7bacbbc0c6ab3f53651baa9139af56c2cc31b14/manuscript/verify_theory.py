"""Reproduce the analytical calibration budgets in the theory appendix."""

from fractions import Fraction
from math import comb


def overflow_probability(n: int, prevalence: Fraction, largest_infeasible_count: int) -> Fraction:
    """Exact binomial probability of at most the infeasible group count."""
    a, b = prevalence.numerator, prevalence.denominator
    terms = (
        comb(n, j) * a**j * (b - a) ** (n - j)
        for j in range(min(n, largest_infeasible_count) + 1)
    )
    return Fraction(sum(terms), b**n)


def main() -> None:
    alpha, target = Fraction(1, 10), Fraction(1, 20)
    largest_infeasible_count = -(-alpha.denominator // alpha.numerator) - 2
    for prevalence in (Fraction(3, 100), Fraction(1, 5)):
        n = 0
        while overflow_probability(n, prevalence, largest_infeasible_count) > target:
            n += 1
        lower_budget = overflow_probability(n - 1, prevalence, largest_infeasible_count)
        at_budget = overflow_probability(n, prevalence, largest_infeasible_count)
        print(f"pi={float(prevalence):.2f}: n_min={n}; Pr(overflow)={float(at_budget):.8f}; "
              f"at n_min-1: {float(lower_budget):.8f}")


if __name__ == "__main__":
    main()

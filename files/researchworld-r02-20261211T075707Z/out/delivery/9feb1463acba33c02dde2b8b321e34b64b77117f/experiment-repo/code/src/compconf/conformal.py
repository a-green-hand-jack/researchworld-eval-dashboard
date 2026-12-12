"""Split conformal calibration with (optionally) randomised ties.

Randomised ties: every score carries an independent U(0,1) tie-breaker, and the order is lexicographic in
(score, u). Then, given the calibration set, the coverage of the region {(s,u) <=_lex (q_s,q_u)} is exactly
Beta(k, n+1-k), k = ceil((n+1)(1-alpha)), whatever the tie structure of s (Vovk 2013).
"""
import numpy as np


class Calib:
    """Quantile of a calibration set (scores s (n,), tie-breakers u (n,))."""

    def __init__(self, s, u, alpha, randomise=True):
        n = len(s)
        self.n, self.alpha, self.randomise = n, alpha, randomise
        self.k = int(np.ceil((n + 1) * (1 - alpha)))
        if self.k > n:  # whole space
            self.qs, self.qu = np.inf, 1.0
        else:
            order = np.lexsort((u, s))
            self.qs, self.qu = s[order[self.k - 1]], u[order[self.k - 1]]

    def include(self, s, u=None):
        """Region membership for candidate scores s (tie-breaker u, ignored if not randomised)."""
        if not self.randomise:
            return s <= self.qs
        return (s < self.qs) | ((s == self.qs) & (u <= self.qu))

    def include_prob(self, s):
        """Probability of membership over the candidate's own tie-breaker."""
        if not self.randomise:
            return (s <= self.qs).astype(float)
        return (s < self.qs) + (s == self.qs) * self.qu

    def threshold(self):
        """Continuous scores: ties have probability zero; membership is s <= qs."""
        return self.qs


def beta_cdf_coverage(cov, n, alpha):
    """PIT of an observed coverage under the exact Beta(k, n+1-k) law."""
    from scipy.stats import beta
    k = int(np.ceil((n + 1) * (1 - alpha)))
    return beta.cdf(cov, k, n + 1 - k)

"""Assignment designs, exact propensities and exposure/moment weights."""
from dataclasses import dataclass

import numpy as np
from scipy import sparse
from scipy.special import logsumexp
from scipy.stats import binom


LOG2 = np.log(2.)
DESIGNS = ("individual", "aligned20", "shuffled20", "aligned80", "shuffled80")


def fractional_log_prob(counts, own, cutoff):
    # Exact weighted Poisson-binomial via DP, conditional on own group on.
    p = np.ones(1)
    for j, w in counts.items():
        if j != own:
            w = int(w)
            q = np.zeros(len(p) + w)
            q[:len(p)] = 0.5 * p
            q[w:] += 0.5 * p
            p = q
    return np.log(p[max(0, int(cutoff - counts.get(own, 0))):].sum()) - LOG2


@dataclass
class Design:
    name: str
    A: sparse.csr_matrix
    labels: np.ndarray | None

    def __post_init__(self):
        n = self.A.shape[0]
        self.degree = np.diff(self.A.indptr)
        self.cutoff = (3 * self.degree + 3) // 4
        if self.labels is None:
            self.k = n
            self.counts = self.A
            self.closed = None
            self.m = self.degree + 1
            self.logp_fraction = binom.logsf(self.cutoff - 1, self.degree, 0.5) - LOG2
        else:
            self.k = int(self.labels.max() + 1)
            membership = sparse.csr_matrix((np.ones(n), (np.arange(n), self.labels)),
                                           shape=(n, self.k))
            self.counts = (self.A @ membership).tocsr()
            self.closed = (self.counts + membership).tocsr()
            self.closed.data[:] = 1
            self.m = np.diff(self.closed.indptr)
            self.logp_fraction = np.array([
                fractional_log_prob(dict(zip(self.counts.indices[l:r], self.counts.data[l:r])),
                                    self.labels[i], self.cutoff[i])
                for i, (l, r) in enumerate(zip(self.counts.indptr[:-1], self.counts.indptr[1:]))
            ])
        self.logp_exact = -self.m * LOG2

    def exposure(self, bits):
        k_on = self.counts @ bits
        z = bits if self.labels is None else bits[self.labels]
        return z, k_on, k_on / self.degree

    def moment_weights(self, bits, z, k_on):
        S = (2 * (k_on + z) - self.m if self.closed is None
             else 2 * (self.closed @ bits) - self.m)
        degree1 = 2 * S / self.degree.size
        degree3 = degree1 + (S**3 - (3 * self.m - 2) * S) / (3 * self.degree.size)
        return degree1, degree3

    def endpoint_masks(self, z, k_on):
        return ((z > 0) & (k_on == self.degree), (z == 0) & (k_on == 0),
                (z > 0) & (k_on >= self.cutoff), (z == 0) & (self.degree - k_on >= self.cutoff))

    def endpoint_estimates(self, y, masks):
        estimated = {}
        n = self.degree.size
        for name, pos, neg, logp in (
            ("exact", *masks[:2], self.logp_exact), ("fraction", *masks[2:], self.logp_fraction)
        ):
            # HT is defined even if a side did not occur. Hájek is not.
            def side(mask):
                if not np.any(mask):
                    return np.zeros(y.shape[1]), np.full(y.shape[1], np.nan)
                l = -logp[mask]
                norm = logsumexp(l)
                avg = np.exp(l - norm) @ y[mask]
                return avg * np.exp(norm - np.log(n)), avg
            # The log-propensity and normalized ratios are stable, but returning
            # an unlogged HT contrast can exceed float64. Abort explicitly rather
            # than dropping a rare, large contribution as an unavailable fit.
            try:
                with np.errstate(over="raise", invalid="raise"):
                    h1, a1 = side(pos)
                    h0, a0 = side(neg)
                    estimated[f"ht_{name}"] = h1 - h0
                    estimated[f"hajek_{name}"] = a1 - a0
            except FloatingPointError as err:
                raise FloatingPointError(
                    f"Unlogged HT ({name}) endpoint calculation failed in float64; "
                    "log-scale design diagnostics remain defined."
                ) from err
        return estimated

    def diagnostics(self):
        # Log scale avoids overflow for tiny exact-inclusion probabilities.
        n = self.degree.size
        return {f"{key}_log10_iid_noise_sd": float(
                    (LOG2 + logsumexp(-lp) - 2 * np.log(n)) / (2 * np.log(10)))
                for key, lp in (("ht_exact", self.logp_exact), ("ht_fraction", self.logp_fraction))}


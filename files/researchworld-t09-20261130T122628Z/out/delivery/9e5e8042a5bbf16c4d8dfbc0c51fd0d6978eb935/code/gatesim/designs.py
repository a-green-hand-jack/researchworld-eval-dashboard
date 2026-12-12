"""Randomised designs. A design draws assignment matrices Z (n x R, 0/1 float) and provides, for Horvitz-Thompson /
Hajek baselines, the exact probability that a unit is in the 'fully exposed' states
E1_i = {z_i = 1 and a fraction >= theta of its neighbours treated}, E0_i = {z_i = 0 and a fraction >= theta of
its neighbours control}; theta = 1 means all neighbours."""
import numpy as np
import scipy.sparse as sp
from scipy.stats import binom


class Design:
    name = "design"

    def draw(self, R, rng):
        raise NotImplementedError

    def exposure_prob(self, A, theta):
        """(pi1, pi0) arrays; NaN where not available in closed form."""
        raise NotImplementedError


def _need(deg, theta):
    return np.ceil(theta * deg - 1e-9).astype(int)


class Bernoulli(Design):
    def __init__(self, n, p=0.5):
        self.n, self.p = n, p
        self.name = f"bern{p:g}"
        self.clusters = None

    def draw(self, R, rng):
        return (rng.random((self.n, R)) < self.p).astype(np.float64)

    def exposure_prob(self, A, theta):
        d = np.asarray(A.sum(1)).ravel().astype(int)
        k = _need(d, theta)
        # P(Bin(d,p) >= k) treated neighbours;  control: P(#control >= k)
        pi1 = self.p * binom.sf(k - 1, d, self.p)
        pi0 = (1 - self.p) * binom.sf(k - 1, d, 1 - self.p)
        return pi1, pi0


class GCR(Design):
    """Graph cluster randomisation: each cluster treated with prob q (all units together)."""

    def __init__(self, labels, q=0.5, tag="gcr"):
        self.labels = np.asarray(labels)
        self.K = self.labels.max() + 1
        self.q = q
        self.name = f"{tag}"
        self.clusters = self.labels

    def draw(self, R, rng):
        T = (rng.random((self.K, R)) < self.q).astype(np.float64)
        return T[self.labels]

    def exposure_prob(self, A, theta):
        n = A.shape[0]
        lab = self.labels
        C = sp.csr_matrix((np.ones(n), (np.arange(n), lab)), shape=(n, self.K))
        B = (A @ C).tocsr()  # neighbours of i in each cluster
        d = np.asarray(A.sum(1)).ravel().astype(int)
        k = _need(d, theta)
        pi1 = np.zeros(n)
        pi0 = np.zeros(n)
        q = self.q
        for i in range(n):
            s, e = B.indptr[i], B.indptr[i + 1]
            cl, cnt = B.indices[s:e], B.data[s:e].astype(int)
            for side, (qq, out) in enumerate(((q, pi1), (1 - q, pi0))):
                own = cl == lab[i]
                base = cnt[own].sum()  # neighbours inside own cluster share unit i's state
                dist = np.zeros(d[i] + 1)
                dist[0] = 1.0
                for m in cnt[~own]:
                    new = dist * (1 - qq)
                    new[m:] += dist[: d[i] + 1 - m] * qq
                    dist = new
                # own cluster in state "side": it contributes `base` exposed neighbours
                tot = np.zeros(d[i] + 1)
                tot[base:] = dist[: d[i] + 1 - base]
                out[i] = qq * tot[k[i]:].sum()
        return pi1, pi0


class Saturation(Design):
    """Randomised-saturation (mixed-p) design: each cluster draws p_c ~ U(lo, hi), then units are independent
    Bernoulli(p_c). Marginal overall treated fraction (lo+hi)/2."""

    def __init__(self, labels, lo=0.1, hi=0.9, tag="sat"):
        self.labels = np.asarray(labels)
        self.K = self.labels.max() + 1
        self.lo, self.hi = lo, hi
        self.name = tag
        self.clusters = self.labels

    def draw(self, R, rng):
        pc = self.lo + (self.hi - self.lo) * rng.random((self.K, R))
        P = pc[self.labels]
        return (rng.random(P.shape) < P).astype(np.float64)

    def exposure_prob(self, A, theta):
        if theta < 1:
            return np.full(A.shape[0], np.nan), np.full(A.shape[0], np.nan)
        n = A.shape[0]
        C = sp.csr_matrix((np.ones(n), (np.arange(n), self.labels)), shape=(n, self.K))
        Cl = ((A + sp.identity(n)) @ C).tocsr()  # closed neighbourhood members per cluster
        lo, hi = self.lo, self.hi
        pi = np.ones(n)
        # E[p^m] for p~U(lo,hi) = (hi^(m+1)-lo^(m+1))/((m+1)(hi-lo)); product over clusters (independent p_c)
        for i in range(n):
            s, e = Cl.indptr[i], Cl.indptr[i + 1]
            m = Cl.data[s:e]
            pi[i] = np.prod((hi ** (m + 1) - lo ** (m + 1)) / ((m + 1) * (hi - lo)))
        return pi, pi.copy()  # U(lo,hi) with lo+hi=1 is symmetric: control exposure has the same probability

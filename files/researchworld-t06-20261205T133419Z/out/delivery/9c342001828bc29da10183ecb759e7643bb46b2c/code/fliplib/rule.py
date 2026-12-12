"""The leaderboard's own rank rule as a claim class.
Rule: rank(A) = 1 + #{B : lo_B > hi_A}, [lo, hi] = theta +- Z * SE (Z = 1.96) with SE the sandwich standard error of the BT fit.
Claim `rule` for A: 'rank(A) under the rule is not worse than on the full data', i.e. no model B outside the set separated above A on the
full data becomes separated.  It is false iff some B outside that set satisfies theta_B - theta_A > Z (SE_A + SE_B).
Search: for each candidate B the claim 'theta_A - theta_B + delta_AB > 0' (delta_AB = Z (SE_A + SE_B) at the data of the state searched
from) is a pair claim with an offset (`SepClaim`), solved by the ordinary solvers; the SEs change as votes move, so every witness is
re-checked with the exact rule (refit from beta=0, SEs recomputed) and the search repeated with delta from the witness state (<= `rounds`).
The reported witness is verified under the exact rule, not under the offset claim."""
import numpy as np
from . import bt
from .bt import Y
from .flip import PairClaim

Z = 1.96


class SepClaim(PairClaim):
    """'A is not separated below B': margin = theta_A - theta_B + delta (false when B is separated above A)."""
    kind = "sep"

    def __init__(self, A, B, delta):
        super().__init__(A, B)
        self.delta = float(delta)

    def margin(self, beta, K):
        g, grad = super().margin(beta, K)
        return g + self.delta, grad

    def holds(self, beta, K):
        return beta[self.A] - beta[self.B] + self.delta > 0


def sandwich_se(design, C, lam, beta):
    """Observation-level sandwich SE of theta from cell counts C (G x 3): H^-1 (sum_votes x x' r^2) H^-1, r = y - p."""
    p = bt.sigmoid(design.eta(beta))
    N = C.sum(1)
    H = design.hessian(N * p * (1 - p), lam)
    w = (C * (Y[None, :] - p[:, None]) ** 2).sum(1)
    Mt = design.hessian(w, 0.0)
    Hi = np.linalg.inv(H)
    return np.sqrt(np.diag(Hi @ Mt @ Hi))[:design.K]


def rule_ranks(theta, se, z=Z):
    lo, hi = theta - z * se, theta + z * se
    return 1 + (lo[None, :] > hi[:, None]).sum(1)  # rank of A = 1 + #{B: lo_B > hi_A}


def counts_after(inst, m):
    """G x 3 cell counts after the (integer) moves m."""
    c = inst.C.reshape(-1) - np.bincount(inst.msrc, m, 3 * inst.G)
    t = inst.mtgt >= 0
    c = c + np.bincount(inst.mtgt[t], m[t], 3 * inst.G)
    return c.reshape(-1, 3)


def fit_se(inst, C):
    s, N = bt.sN(C)
    beta = bt.fit(inst.d, s, N, inst.lam, None)
    return beta, sandwich_se(inst.d, C, inst.lam, beta)

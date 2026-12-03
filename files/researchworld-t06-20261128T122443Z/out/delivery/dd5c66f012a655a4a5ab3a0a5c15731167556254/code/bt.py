"""Bradley-Terry engine on class counts.

A *board* is a set of votes aggregated into classes.  Every observed (oriented) pair p has three classes
3p+0 (second item wins, y=0), 3p+1 (tie, y=1/2) and 3p+2 (first item wins, y=1); a board is the count
vector n over classes.  Model: P(first wins in pair p) = sigmoid(D[p] @ theta).  D[p] = e_i - e_j, plus an
optional extra column (home advantage) for NBA.  Fit: maximum likelihood with ties as half-win and a
tiny ridge `lam` on the item scores only (identifiability; recorded in every result).
All votes of one class are interchangeable, so removal/flip/addition act on counts and a refit costs ~ms.
"""
import numpy as np
from scipy import sparse

LAM = 1e-3  # ridge on item scores (not on the home-advantage column)


def sigmoid(z):
    return 0.5 * (1.0 + np.tanh(0.5 * z))


class Board:
    """Aggregated pairwise-comparison data.

    names: item names (K_items); D: (P, K) design; n: (3P,) class counts;
    clusters: optional sparse (G, 3P) matrix of class counts per dependence cluster (rows sum to n)."""

    def __init__(self, names, D, n, clusters=None, n_extra=0, label=""):
        self.names = list(names)
        self.M = len(names)
        self.D = np.asarray(D, float)
        self.P, self.K = self.D.shape
        self.n = np.asarray(n, float)
        self.clusters = clusters
        self.n_extra = n_extra
        self.label = label
        self.y = np.tile([0.0, 0.5, 1.0], self.P)          # outcome of each class
        self.cp = np.repeat(np.arange(self.P), 3)           # pair of each class
        self.ridge = np.concatenate([np.full(self.M, LAM), np.zeros(self.K - self.M)])
        self.N = float(self.n.sum())

    # ----- aggregated per-pair statistics
    def pair_stats(self, n):
        n3 = n.reshape(self.P, 3)
        return n3.sum(1), n3[:, 1] * 0.5 + n3[:, 2]

    def with_counts(self, n):
        b = Board.__new__(Board)
        b.__dict__.update(self.__dict__)
        b.n = np.asarray(n, float)
        b.N = float(b.n.sum())
        return b


def loglik(bd, n, th):
    npair, s = bd.pair_stats(n)
    z = bd.D @ th
    # s*log sig(z) + (npair-s)*log sig(-z)
    ll = -(s * np.logaddexp(0, -z) + (npair - s) * np.logaddexp(0, z)).sum()
    return ll - 0.5 * (bd.ridge * th * th).sum()


def grad_hess(bd, n, th, want_hess=True):
    npair, s = bd.pair_stats(n)
    p = sigmoid(bd.D @ th)
    g = bd.D.T @ (s - npair * p) - bd.ridge * th
    if not want_hess:
        return g, None, p
    wt = npair * p * (1 - p)
    H = (bd.D.T * wt) @ bd.D + np.diag(bd.ridge)
    return g, H, p


def fit(bd, n=None, th0=None, tol=1e-10, maxit=100):
    """Full Newton MLE with backtracking; returns theta."""
    n = bd.n if n is None else n
    th = np.zeros(bd.K) if th0 is None else th0.copy()
    ll = loglik(bd, n, th)
    for _ in range(maxit):
        g, H, _ = grad_hess(bd, n, th)
        if np.abs(g).max() < tol:
            break
        step = np.linalg.solve(H, g)
        t = 1.0
        while True:
            th2 = th + t * step
            ll2 = loglik(bd, n, th2)
            if ll2 >= ll - 1e-14 or t < 1e-8:
                break
            t *= 0.5
        th, ll = th2, ll2
    return th


class Chord:
    """Warm-started refit with a cached inverse Hessian (chord Newton); exact to `tol` in the gradient."""

    def __init__(self, bd, n, th, tol=1e-9):
        self.bd, self.tol = bd, tol
        self.n = n.copy()
        self.th = th.copy()
        self.refresh()

    def refresh(self):
        g, H, self.p = grad_hess(self.bd, self.n, self.th)
        self.Hinv = np.linalg.inv(H)

    def refit(self):
        bd = self.bd
        for it in range(60):
            g, _, self.p = grad_hess(bd, self.n, self.th, want_hess=False)
            if np.abs(g).max() < self.tol:
                return it
            self.th = self.th + self.Hinv @ g
            if it == 3 or it == 8:
                self.refresh()
        self.th = fit(bd, self.n, self.th)
        self.refresh()
        return 99


def contrast(bd, a, b):
    c = np.zeros(bd.K)
    c[a], c[b] = 1.0, -1.0
    return c


# ----- first-order (influence) quantities -----------------------------------------------------------------
def influences(bd, n, th, c, Hinv=None):
    """Per-class first-order reduction of Delta = c@theta for removal of one vote of the class (r_rem),
    and for flipping one decisive vote of the class to the opposite outcome (r_flip; tie classes -inf).
    Positive = lowers Delta.  Also returns w (per pair) = D H^-1 c."""
    if Hinv is None:
        _, H, p = grad_hess(bd, n, th)
        Hinv = np.linalg.inv(H)
    else:
        p = sigmoid(bd.D @ th)
    u = Hinv @ c
    w = bd.D @ u                                   # (P,)
    wc, pc = w[bd.cp], p[bd.cp]
    r_rem = (bd.y - pc) * wc
    r_flip = (2 * bd.y - 1.0) * wc
    r_flip[1::3] = -np.inf
    return r_rem, r_flip, w


def first_order_k(r, n, delta):
    """Smallest number of votes (classes taken in decreasing r, counts n) whose summed first-order effect
    reaches delta.  Returns (k_int, k_frac, mean_top_influence) or (inf, inf, nan) if unreachable."""
    pos = (r > 0) & (n > 0)
    if not pos.any():
        return np.inf, np.inf, np.nan
    idx = np.where(pos)[0]
    o = idx[np.argsort(-r[idx], kind="stable")]
    cum = np.cumsum(n[o] * r[o])
    if cum[-1] < delta:
        return np.inf, np.inf, np.nan
    j = int(np.searchsorted(cum, delta))
    prev_cum = cum[j - 1] if j > 0 else 0.0
    prev_n = n[o[:j]].sum()
    need = delta - prev_cum
    extra = need / r[o[j]]
    k_frac = prev_n + extra
    k_int = prev_n + np.ceil(extra - 1e-12)
    return float(k_int), float(k_frac), float(delta / k_frac)


def n_eff_sd(r, n):
    """Participation ratio of the influences and their root-sum-square (infinitesimal-jackknife SD)."""
    m = np.isfinite(r) & (n > 0)
    a = (n[m] * np.abs(r[m])).sum()
    q = (n[m] * r[m] ** 2).sum()
    return a * a / q, np.sqrt(q)

"""Bradley-Terry / logistic fit on aggregated (group, outcome) cell counts.

A *design* is a set of G groups.  Group g compares model ga[g] (first side) with gb[g]
(second side); eta_g = theta[ga]-theta[gb] + h*gh[g] where h is an optional home-advantage
parameter (sports) and gh[g] in {0,1}.  Votes in a group fall in three cells:
0 = first side wins (y=1), 1 = second side wins (y=0), 2 = tie (y=1/2, "half-win" convention).
The fit depends on the data only through s_g = n_win + n_tie/2 and N_g = total votes.

Loss: -sum_g [ s_g log p_g + (N_g-s_g) log(1-p_g) ] + lam/2 * ||theta||^2   (h unpenalised).
"""
import numpy as np

Y = np.array([1.0, 0.0, 0.5])


class Design:
    def __init__(self, K, ga, gb, gh=None, use_home=False, names=None):
        self.K = int(K)
        self.ga = np.asarray(ga, dtype=np.int64)
        self.gb = np.asarray(gb, dtype=np.int64)
        self.G = len(self.ga)
        self.gh = np.zeros(self.G) if gh is None else np.asarray(gh, dtype=float)
        self.use_home = bool(use_home)
        self.P = self.K + (1 if use_home else 0)
        self.names = names

    # eta for parameter vector beta
    def eta(self, beta):
        e = beta[self.ga] - beta[self.gb]
        if self.use_home:
            e = e + beta[self.K] * self.gh
        return e

    def xdot(self, u):
        """x_g . u for every group (u in parameter space)."""
        e = u[self.ga] - u[self.gb]
        if self.use_home:
            e = e + u[self.K] * self.gh
        return e

    def scatter(self, v):
        """X^T v for per-group vector v."""
        out = np.zeros(self.P)
        out[:self.K] = np.bincount(self.ga, v, self.K) - np.bincount(self.gb, v, self.K)
        if self.use_home:
            out[self.K] = (v * self.gh).sum()
        return out

    def hessian(self, W, lam):
        """X^T diag(W) X + lam on theta."""
        K, P = self.K, self.P
        H = np.zeros((P, P))
        d = np.bincount(self.ga, W, K) + np.bincount(self.gb, W, K)
        H[np.arange(K), np.arange(K)] = d
        np.add.at(H, (self.ga, self.gb), -W)
        np.add.at(H, (self.gb, self.ga), -W)
        if self.use_home:
            h = self.gh * W
            hv = np.bincount(self.ga, h, K) - np.bincount(self.gb, h, K)
            H[:K, K] = hv
            H[K, :K] = hv
            H[K, K] = (self.gh * h).sum()
        H[np.arange(K), np.arange(K)] += lam
        if self.use_home:
            H[K, K] += 1e-9
        return H


def sN(counts):
    """s_g and N_g from G x 3 counts."""
    s = counts[:, 0] + 0.5 * counts[:, 2]
    N = counts.sum(1)
    return s, N


def sigmoid(x):
    return 0.5 * (1.0 + np.tanh(0.5 * x))


def fit(design, s, N, lam, beta0=None, maxit=60):
    """Newton MLE on (s_g, N_g); returns beta (length P). Convex, ridge makes it strictly so."""
    beta = np.zeros(design.P) if beta0 is None else beta0.copy()
    pen = np.zeros(design.P)
    pen[:design.K] = lam

    def loss(b):
        e = design.eta(b)
        return (-(s * -np.logaddexp(0, -e) + (N - s) * -np.logaddexp(0, e)).sum()
                + 0.5 * (pen * b * b).sum())

    f = loss(beta)
    for _ in range(maxit):
        p = sigmoid(design.eta(beta))
        grad = -design.scatter(s - N * p) + pen * beta
        if np.abs(grad).max() < 1e-8:
            break
        H = design.hessian(N * p * (1 - p), lam)
        step = np.linalg.solve(H, grad)
        t = 1.0
        while t > 1e-6:
            fn = loss(beta - t * step)
            if fn <= f + 1e-14 * abs(f):
                break
            t *= 0.5
        beta = beta - t * step
        f = fn
        if np.abs(t * step).max() < 1e-12:
            break
    return beta


def fit_state(design, s, N, lam, beta0=None):
    """Fit and return everything the influence calculus needs."""
    beta = fit(design, s, N, lam, beta0)
    p = sigmoid(design.eta(beta))
    H = design.hessian(N * p * (1 - p), lam)
    return beta, p, H



"""Interventional (marginal) value function with an explicit background set, and cost accounting."""
import numpy as np, itertools


class Game:
    """v(S) = mean_b f(x_S, B_b,not S). n_evals counts model evaluations (rows passed to f)."""

    def __init__(self, f, x, B, chunk=200000):
        self.f, self.x, self.B = f, np.asarray(x, float), np.asarray(B, float)
        self.d, self.nb, self.chunk = len(self.x), len(self.B), chunk
        self.n_evals = 0
        self.v0 = float(f(self.B).mean()); self.vN = float(f(self.x[None])[0])  # null / grand coalition
        self.n_evals += self.nb + 1

    def v(self, S):
        """S: bool [m,d] -> [m]"""
        S = np.asarray(S, bool); m = len(S); out = np.empty(m)
        per = max(1, self.chunk // self.nb)
        for a in range(0, m, per):
            s = S[a:a + per]
            X = np.where(s[:, None, :], self.x[None, None, :], self.B[None, :, :]).reshape(-1, self.d)
            out[a:a + per] = self.f(X).reshape(len(s), self.nb).mean(1)
            self.n_evals += len(X)
        return out


def exact_shapley(game, max_d=22):
    """Exact interventional Shapley values by full enumeration of 2^d coalitions (d small)."""
    d = game.d
    assert d <= max_d
    S = ((np.arange(2 ** d)[:, None] >> np.arange(d)[None, :]) & 1).astype(bool)
    val = game.v(S)
    size = S.sum(1)
    from math import factorial
    w = np.array([factorial(k) * factorial(d - k - 1) / factorial(d) for k in range(d)])
    phi = np.zeros(d)
    idx = np.arange(2 ** d)
    for j in range(d):
        on = S[:, j]
        i_on = idx[on]; i_off = i_on - (1 << j)
        phi[j] = np.sum(w[size[i_off]] * (val[i_on] - val[i_off]))
    return phi

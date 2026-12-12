"""Softmax-regression predictor on polynomial features (cross-entropy or clr least-squares fit)."""
import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax, log_softmax
from .gen import feats

DELTA = 1e-4


def clr(y, delta=DELTA):
    z = (y + delta) / (1 + y.shape[1] * delta)
    l = np.log(z)
    return l - l.mean(1, keepdims=True)


class SoftmaxReg:
    def __init__(self, degree=3, loss="ce", l2=1e-4):
        self.degree, self.loss, self.l2 = degree, loss, l2

    def fit(self, x, y):
        F = feats(x, self.degree)
        self.mu = F[:, 1:].mean(0)
        self.sdv = F[:, 1:].std(0) + 1e-9
        F = self._std(F)
        n, d = F.shape
        K = y.shape[1]
        if self.loss == "clr":
            T = clr(y)
            A = F.T @ F + self.l2 * n * np.eye(d)
            self.W = np.linalg.solve(A, F.T @ T)
        else:
            def fg(w):
                W = w.reshape(d, K)
                L = log_softmax(F @ W, axis=1)
                f = -(y * L).sum() / n + 0.5 * self.l2 * (W ** 2).sum()
                g = F.T @ (np.exp(L) - y) / n + self.l2 * W
                return f, g.ravel()
            r = minimize(fg, np.zeros(d * K), jac=True, method="L-BFGS-B", options={"maxiter": 300})
            self.W = r.x.reshape(d, K)
        return self

    def _std(self, F):
        F = F.copy()
        F[:, 1:] = (F[:, 1:] - self.mu) / self.sdv
        return F

    def predict(self, x):
        return softmax(self._std(feats(x, self.degree)) @ self.W, axis=1)


class SoftmaxHead:
    """Multinomial logistic head on fixed features, soft-label cross-entropy (predictor (ii) on CIFAR-10H)."""

    def __init__(self, l2=1e-3):
        self.l2 = l2

    def fit(self, X, y):
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-6
        F = np.hstack([np.ones((len(X), 1)), (X - self.mu) / self.sd])
        n, d = F.shape; K = y.shape[1]

        def fg(w):
            W = w.reshape(d, K)
            L = log_softmax(F @ W, axis=1)
            f = -(y * L).sum() / n + 0.5 * self.l2 * (W[1:] ** 2).sum()
            g = F.T @ (np.exp(L) - y) / n
            g[1:] += self.l2 * W[1:]
            return f, g.ravel()
        r = minimize(fg, np.zeros(d * K), jac=True, method="L-BFGS-B", options={"maxiter": 500})
        self.W = r.x.reshape(d, K)
        return self

    def predict(self, X):
        F = np.hstack([np.ones((len(X), 1)), (X - self.mu) / self.sd])
        return softmax(F @ self.W, axis=1)

"""Fractional multinomial-logit predictor: softmax(W [1,x]) fitted to soft (composition) targets."""
import numpy as np
from scipy.optimize import minimize
from scipy.special import log_softmax, softmax


class FracLogit:
    def __init__(self, ridge=1e-3):
        self.ridge = ridge

    def fit(self, X, Y):
        n, d = X.shape
        K = Y.shape[1]
        Z = np.hstack([np.ones((n, 1)), X])
        self.K = K

        def f(w):
            W = np.vstack([w.reshape(K - 1, d + 1), np.zeros((1, d + 1))])
            L = log_softmax(Z @ W.T, axis=1)
            loss = -(Y * L).sum() / n + self.ridge * (W ** 2).sum()
            G = (np.exp(L) - Y).T @ Z / n + 2 * self.ridge * W
            return loss, G[:K - 1].ravel()

        res = minimize(f, np.zeros((K - 1) * (d + 1)), jac=True, method="L-BFGS-B")
        self.W = np.vstack([res.x.reshape(K - 1, d + 1), np.zeros((1, d + 1))])
        return self

    def predict(self, X):
        Z = np.hstack([np.ones((len(X), 1)), X])
        P = softmax(Z @ self.W.T, axis=1)
        P = np.maximum(P, 1e-9)
        return P / P.sum(1, keepdims=True)

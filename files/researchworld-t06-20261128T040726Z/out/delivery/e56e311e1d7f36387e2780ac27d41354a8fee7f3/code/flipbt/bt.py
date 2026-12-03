"""Bradley-Terry logistic model on aggregated comparison classes.

A *class* c is an ordered pair (a, b) (plus, for sports, "a is the home side").
Its design row is x_c = e_a - e_b (+ a home indicator column when a home
advantage parameter is fitted).  P(a beats b) = sigma(x_c . beta).  Outcomes
carry a level in {0, 1/2, 1} (loss, tie as half-win, win).  The log-likelihood
depends on the data only through n_c (comparisons) and S_c (sum of levels):

    ll = sum_c  S_c * eta_c - n_c * softplus(eta_c),   eta = X beta.

beta = (theta_1..theta_K, extras).  theta is identified up to a constant; we fix
sum(theta) = 0 by optimising in an orthonormal basis B of that subspace.
"""
from __future__ import annotations

import numpy as np

ELO = 400.0 / np.log(10.0)  # theta (natural log-odds) -> Elo points


def sigmoid(x):
    return 0.5 * (1.0 + np.tanh(0.5 * x))


def softplus(x):
    return np.logaddexp(0.0, x)


class Design:
    """Fixed model structure: design matrix and the identifiability basis."""

    def __init__(self, X: np.ndarray, K: int, names: list[str], levels: np.ndarray, extras: list[str] | None = None):
        self.X = np.asarray(X, float)
        self.K = K
        self.names = names
        self.levels = np.asarray(levels, float)
        self.extras = extras or []
        self.p = K + len(self.extras)
        # orthonormal basis of {sum theta = 0} x R^extras
        Q, _ = np.linalg.qr(np.vstack([np.ones((1, K)), np.eye(K)[:-1]]).T)  # K x K, first col = 1/sqrt(K)
        Bt = Q[:, 1:]
        B = np.zeros((self.p, self.p - 1))
        B[:K, : K - 1] = Bt
        for j in range(len(self.extras)):
            B[K + j, K - 1 + j] = 1.0
        self.B = B
        self.XB = self.X @ B


def fit(des: Design, n: np.ndarray, S: np.ndarray, beta0: np.ndarray | None = None, maxit: int = 60, tol: float = 1e-8, bound: float = 12.0):
    """Damped Newton MLE.  Returns (beta, ok).  ok=False if the MLE does not
    exist (divergence / separation) or the Hessian is singular (disconnected)."""
    XB = des.XB
    phi = np.zeros(XB.shape[1]) if beta0 is None else des.B.T @ beta0
    eta = XB @ phi
    ll = float(S @ eta - n @ softplus(eta))
    for _ in range(maxit):
        p = sigmoid(eta)
        g = XB.T @ (S - n * p)
        w = n * p * (1.0 - p)
        H = XB.T @ (XB * w[:, None])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            return des.B @ phi, False
        if not np.all(np.isfinite(step)):
            return des.B @ phi, False
        t = 1.0
        while True:
            phi_new = phi + t * step
            eta_new = XB @ phi_new
            ll_new = float(S @ eta_new - n @ softplus(eta_new))
            if ll_new >= ll - 1e-12 or t < 1e-6:
                break
            t *= 0.5
        phi, eta, dll = phi_new, eta_new, ll_new - ll
        ll = ll_new
        if float(g @ step) < tol:  # Newton decrement (half the predicted ll gain)
            break
        if np.max(np.abs(phi)) > bound * 3:  # runaway = separation
            return des.B @ phi, False
    beta = des.B @ phi
    p = sigmoid(eta)
    g = XB.T @ (S - n * p)
    ok = bool(np.max(np.abs(g)) < 1e-4 * max(1.0, n.sum()) ** 0.5 and np.max(np.abs(beta[: des.K])) < bound)
    return beta, ok


def fisher_pinv(des: Design, beta: np.ndarray, n: np.ndarray):
    """(H^+) in full parameter space, H = X' diag(n p (1-p)) X, restricted to the
    identifiable subspace.  Returns None when singular."""
    p = sigmoid(des.X @ beta)
    w = n * p * (1.0 - p)
    H = des.XB.T @ (des.XB * w[:, None])
    try:
        Hinv = np.linalg.inv(H)
    except np.linalg.LinAlgError:
        return None, p
    return des.B @ Hinv @ des.B.T, p


def contrast(des: Design, i: int, j: int) -> np.ndarray:
    v = np.zeros(des.p)
    v[i] = 1.0
    v[j] = -1.0
    return v


def covariances(des: Design, beta: np.ndarray, cnt: np.ndarray):
    """Returns (Hp, Vrob, p): Hp = model-based covariance H^+ (valid when each comparison is a
    Bernoulli(p) draw; too large when half-win ties reduce the variance of the outcome), and the
    sandwich covariance Vrob = H^+ M H^+ with M = sum_c [sum_l cnt_cl (level_l - p_c)^2] x_c x_c'
    (empirical outcome variance around the fitted probability; matches the battle-level bootstrap)."""
    n = cnt.sum(1)
    Hp, p = fisher_pinv(des, beta, n)
    if Hp is None:
        return None, None, p
    m = (cnt * (des.levels[None, :] - p[:, None]) ** 2).sum(1)
    M = des.X.T @ (des.X * m[:, None])
    return Hp, Hp @ M @ Hp, p

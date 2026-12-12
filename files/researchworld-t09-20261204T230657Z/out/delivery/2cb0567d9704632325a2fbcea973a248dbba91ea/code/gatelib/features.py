"""Feature maps of the regression estimator and batched exposure computation.

An estimator is OLS of y on [1, phi(T, F, Z, F2, d)] fitted on the experimental data; the GATE
estimate is the mean over units of fitted(all treated) - fitted(all control), where the
counterfactual feature vector is phi evaluated at (T,F,F2)=(1,1,1), Z=d  (resp. 0).
For these shared-coefficient models this equals c'beta with c = mean_i[phi_i(1) - phi_i(0)].
"""
import numpy as np
import scipy.sparse as sp

# name -> list of column names (each a function of T,F,Z,F2,d, dbar)
FEATURES = {
    "frac":      ["T", "F"],
    "count":     ["T", "Z"],
    "both":      ["T", "F", "Z"],
    "frac_int":  ["T", "F", "TF"],
    "frac_quad": ["T", "F", "F2sq"],       # quadratic in F (flexible, curvature-aware)
    "twohop":    ["T", "F", "F2"],
    "count_dm":  ["T", "Zc"],              # count de-meaned by degree: Z - p*d  (needs p)
    "frac_deg":  ["T", "F", "logd"],       # fraction + log-degree control
    "count_deg": ["T", "Z", "logd"],       # count + log-degree control
}


def col(name, T, F, Z, F2, d, p, dbar, ld):
    if name == "T":
        return T
    if name == "F":
        return F
    if name == "Z":
        return Z
    if name == "F2":
        return F2
    if name == "TF":
        return T * F
    if name == "F2sq":
        return F * F
    if name == "Zc":
        return Z - p * d
    if name == "logd":
        return ld + 0 * T
    raise ValueError(name)


class Exposure:
    """Holds graph quantities; computes F, Z, F2 for a batch of assignments T (n x R)."""

    def __init__(self, A):
        self.A = sp.csr_matrix(A)
        self.n = A.shape[0]
        self.d = np.asarray(A.sum(1)).ravel()
        self.dbar = self.d.mean()
        self.W = sp.diags(1.0 / self.d) @ self.A
        # second-hop: (W W T - w2ii T)/(1-w2ii)  [excludes own treatment, so all-treated -> 1]
        w2ii = np.asarray((self.W.multiply(self.W.T)).sum(1)).ravel()  # sum_j W_ij W_ji
        self.w2ii = w2ii
        self.ld = np.log(self.d)[:, None]

    def exposures(self, T, need_f2=False):
        Z = self.A @ T
        F = Z / self.d[:, None]
        F2 = None
        if need_f2:
            F2 = (self.W @ F - self.w2ii[:, None] * T) / (1 - self.w2ii)[:, None]
        return F, Z, F2


def design_matrix(fmap, T, F, Z, F2, d, p, dbar, ld):
    return [col(c, T, F, Z, F2, d[:, None], p, dbar, ld) for c in FEATURES[fmap]]


def contrast(fmap, d, p, dbar, ld):
    """c = mean_i [phi_i(all 1) - phi_i(all 0)] (intercept cancels)."""
    n = len(d)
    one = np.ones((n, 1))
    zero = np.zeros((n, 1))
    d2 = d[:, None]
    c1 = design_matrix(fmap, one, one, d2, one, d, p, dbar, ld)
    c0 = design_matrix(fmap, zero, zero, 0 * d2, zero, d, p, dbar, ld)
    return np.array([np.mean(a - b) for a, b in zip(c1, c0)])


def ols_batch(cols, y, ridge=0.0):
    """Batched OLS with intercept. cols: list of (n x R) arrays, y (n x R). Returns coef (R x (k+1))."""
    n, R = y.shape
    k = len(cols)
    X = np.empty((R, n, k + 1))
    X[:, :, 0] = 1.0
    for j, c in enumerate(cols):
        X[:, :, j + 1] = (c if c.shape == y.shape else np.broadcast_to(c, y.shape)).T
    Y = y.T
    G = np.einsum("rni,rnj->rij", X, X)
    b = np.einsum("rni,rn->ri", X, Y)
    if ridge:
        G = G + ridge * np.eye(k + 1)[None]
    return np.linalg.solve(G, b[:, :, None])[:, :, 0]

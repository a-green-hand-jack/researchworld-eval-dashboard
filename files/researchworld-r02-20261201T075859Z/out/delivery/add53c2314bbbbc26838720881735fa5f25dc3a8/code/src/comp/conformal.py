import numpy as np


def conf_quantile(s, alpha):
    """finite-sample split-conformal threshold: the ceil((n+1)(1-alpha))-th smallest score."""
    n = len(s)
    k = int(np.ceil((n + 1) * (1 - alpha)))
    if k > n:
        return np.inf
    return np.sort(s)[k - 1]


def mondrian_quantiles(s, g, alpha, ng):
    return np.array([conf_quantile(s[g == k], alpha) for k in range(ng)])


def gcc_thresholds(s_cal, Phi_cal, Phi_te, alpha, tol=1e-4):
    """Gibbs-Cherian-Candes split-conformal threshold with the finite-dimensional class Phi(x)^T beta (conditional guarantees
    for every subgroup in the span; Phi has an intercept).  The test point is included iff s <= Phi(x)^T beta_hat^{(s)}, where
    beta_hat^{(s)} is the (1-alpha) quantile regression of the calibration scores plus the test point with imputed score s.
    The included set of s is a half line; its right end is found by bisection.  One bisection per distinct row of Phi_te."""
    from scipy.optimize import linprog
    n, d = Phi_cal.shape
    tau = 1 - alpha

    def fit(P, s):
        m = len(s)
        # min tau*sum(u) + (1-tau)*sum(v) s.t. P b + u - v = s ... residual r = s - P b = u - v
        c = np.r_[np.zeros(d), tau * np.ones(m), (1 - tau) * np.ones(m)]
        A = np.c_[P, np.eye(m), -np.eye(m)]
        res = linprog(c, A_eq=A, b_eq=s, bounds=[(None, None)] * d + [(0, None)] * (2 * m), method="highs")
        return res.x[:d]

    uniq, inv = np.unique(Phi_te, axis=0, return_inverse=True)
    inv = inv.ravel()
    out = np.empty(len(uniq))
    smax = s_cal.max()
    for k, f in enumerate(uniq):
        P = np.vstack([Phi_cal, f])

        def inc(s):
            b = fit(P, np.r_[s_cal, s])
            return s <= f @ b + 1e-12
        lo, hi = 0.0, 2 * smax + 1e-9
        if inc(hi):
            out[k] = np.inf
            continue
        if not inc(lo):
            out[k] = 0.0
            continue
        while hi - lo > tol * max(smax, 1e-9):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if inc(mid) else (lo, mid)
        out[k] = lo
    return out[inv]

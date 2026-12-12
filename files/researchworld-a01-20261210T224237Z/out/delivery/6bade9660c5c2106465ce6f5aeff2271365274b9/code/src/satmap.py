"""Saturating effort map: closing a share of the task headroom gets more expensive, c_t(delta) = -kappa_t ln(1 - delta/h_t), kappa_t = h_t/g_t
(so c_t'(0) = 1/g_t: the first points cost 1 FTE per g_t points, as in the linear map).  Convex separable cost, concave score rules
(power mean rho <= 1, incl. mean rho=1 and geometric rho=0): the KKT system c_t'(d_t) = lam * dphi(s_t+d_t) is solved by nested bisection,
vectorised over targets.  Returns total effort (FTE) and the per-task allocation; inf where the target cannot reach tau."""
import numpy as np

def solve_sat_pm(s0, U, tau, rho, g, iters=80):
    T, m = s0.shape; h = U[None, :] - s0; kap = h / g[None, :]
    phi = (lambda x: np.log(x)) if rho == 0 else (lambda x: x ** rho / rho)
    need = m * phi(tau)                                             # sum phi(s+d) >= need
    cur = phi(np.maximum(s0, 1e-300)).sum(1) if rho <= 0 else phi(s0).sum(1)
    def alloc(lam):                                                 # per-task d solving kap*(s+d)^(1-rho) = lam*(h-d), d in [0,h)
        lo = np.zeros_like(h); hi = h.copy()
        for _ in range(60):
            mid = (lo + hi) / 2; x = s0 + mid
            f = kap * np.maximum(x, 1e-300) ** (1 - rho) - lam[:, None] * (h - mid)
            lo = np.where(f < 0, mid, lo); hi = np.where(f < 0, hi, mid)
        d = (lo + hi) / 2
        return np.where(kap * np.maximum(s0, 1e-300) ** (1 - rho) >= lam[:, None] * h, 0.0, d)  # corner at 0
    lo = np.zeros(T); hi = np.full(T, 1e9)
    for _ in range(iters):
        mid = np.sqrt(np.maximum(lo, 1e-12) * hi)           # geometric bisection on lam
        d = alloc(mid); tot = phi(np.maximum(s0 + d, 1e-300)).sum(1)
        lo = np.where(tot < need, mid, lo); hi = np.where(tot < need, hi, mid)
    d = alloc(hi)
    ok = phi(np.maximum(s0 + d, 1e-300)).sum(1) >= need - 1e-6 * np.abs(need) - 1e-9
    eff = (-kap * np.log(np.maximum(1 - d / h, 1e-300))).sum(1)
    return np.where(ok, eff, np.inf), d

def solve_sat_min(s0, U, tau, g):
    h = U[None, :] - s0; kap = h / g[None, :]; d = np.maximum(tau[:, None] - s0, 0.0)
    eff = (-kap * np.log(np.maximum(1 - d / h, 1e-300))).sum(1)
    return np.where((d < h).all(1) | (d == 0).all(1), eff, np.inf), d

"""H9: REG-A's corner estimate as a linear function of the outcomes, its worst-case bias under a curvature bound, and the
Armstrong-Kolesar interval (pre-registration rev. 10).

The weights depend on the assignment only. The bound is over functions of the exposure e1 with |f''| <= M, solved as a
linear programme on a grid of K + 1 nodes of [0, 1]; the class scales with M, so one programme at M = 1 gives every M.
"""

import numpy as np
import scipy.sparse as sp
from scipy import optimize, stats

from . import dgp

GRID = 1000  # intervals of the exposure grid on [0, 1] (rev. 10)
ALPHA = 0.05


def corner_weights(e1, z):
    """Weights of REG-A's two corner predictions: est = sum over arm 1 of v_1i y_i - sum over arm 0 of v_0i y_i.

    v_w = X_w (X_w' X_w)^{-1} c_w with X_w = [1, e1] over the units of arm w and c_w the corner (1, w).
    Returns {w: (units of arm w, v_w)}.
    """
    weights = {}
    for w in (0, 1):
        m = z == w
        X = np.column_stack([np.ones(m.sum()), e1[m]])
        weights[w] = (m, X @ np.linalg.solve(X.T @ X, np.array([1.0, float(w)])))
    return weights


def worst_bias(e1, weights, K=GRID):
    """sup of |B(f)| over f on [0, 1] with |f''| <= 1, where B(f) is the bias of the corner estimate under f.

    B(f) = sum over arm 1 of v_1i f(e1_i) - f(1) - sum over arm 0 of v_0i f(e1_i) + f(0), the bias of REG-A's corner
    predictions with the mean f of the exposure. f is piecewise linear on K + 1 nodes k / K with f_0 = 0, and
    |f_{k+1} - 2 f_k + f_{k-1}| <= h^2 (h = 1 / K). The class is symmetric, so sup |B| = sup B: one programme per call.
    B is invariant to adding a linear function of e1 and to a constant, so the pinned f_0 = 0 is without loss.
    """
    coef = np.zeros(K + 1)
    for w, sign in ((1, 1.0), (0, -1.0)):
        m, v = weights[w]
        pos = e1[m] * K
        k = np.minimum(np.floor(pos), K - 1).astype(int)
        t = pos - k
        np.add.at(coef, k, sign * v * (1.0 - t))
        np.add.at(coef, k + 1, sign * v * t)
    coef[K] -= 1.0
    coef[0] += 1.0
    h = 1.0 / K
    D = sp.diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(K - 1, K + 1), format="csr")
    A_ub = sp.vstack([D, -D], format="csr")
    b_ub = np.full(2 * (K - 1), h * h)
    bounds = [(0.0, 0.0)] + [(None, None)] * K
    res = optimize.linprog(-coef, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
    if res.status != 0:
        raise RuntimeError(f"bias programme failed: {res.message}")
    return float(-res.fun)


def shape_curvature(mech, grid=200001):
    """sup |f''| of the exposure shape of a mechanism with gamma = 1 (0 for the mechanisms linear in e1 within an arm).

    Saturating: kappa^2 / log(1 + kappa), attained at e1 = 0; the sweep family sat_k<kappa> the same. Sigmoid: the maximum of the second derivative on a grid.
    Returns NaN for mechanisms whose response is not a function of e1 (two_hop, equilibrium).
    """
    if mech in ("linear", "interaction"):
        return 0.0
    if mech == "saturating":
        kappa = 4.0
        return kappa * kappa / np.log1p(kappa)
    if dgp.sat_kappa(mech) is not None:  # the sweep family (rev. 13): kappa^2 / log(1 + kappa), 0 at kappa = 0
        kappa = dgp.sat_kappa(mech)
        return kappa * kappa / np.log1p(kappa) if kappa > 0 else 0.0
    if mech == "sigmoid":
        e = np.linspace(0.0, 1.0, grid)
        h = e[1] - e[0]
        f = dgp.exposure_shape(mech, e)
        d2 = (f[2:] - 2 * f[1:-1] + f[:-2]) / h ** 2
        return float(np.abs(d2).max())
    return float("nan")


def crit(t, alpha=ALPHA, steps=80):
    """Non-central critical value of Armstrong and Kolesar (2018): the 1 - alpha quantile of |Z + t|, by bisection.

    Accepts a scalar or an array of t >= 0 (negative t is taken as |t|, the distribution is symmetric).
    """
    t = np.abs(np.asarray(t, dtype=float))
    lo, hi = np.zeros_like(t), t + 10.0
    for _ in range(steps):
        mid = (lo + hi) / 2
        cover = stats.norm.cdf(mid - t) - stats.norm.cdf(-mid - t)
        below = cover < 1.0 - alpha
        lo = np.where(below, mid, lo)
        hi = np.where(below, hi, mid)
    return (lo + hi) / 2


def breakdown_curvature(est, se, b1, alpha=ALPHA, steps=80):
    """Smallest M >= 0 at which the interval est +/- crit(M b1 / se) se includes zero, for arrays of replications.

    The interval grows with M, so the set of M that include zero is an upper ray. M = 0 where the HC1 interval already
    includes zero; M = inf where the bias bound is zero and the estimate is outside the interval at every M.
    """
    est, se, b1 = (np.asarray(a, dtype=float) for a in (est, se, b1))
    r = np.abs(est) / se
    lo, hi = np.zeros_like(r), r + 10.0
    for _ in range(steps):
        mid = (lo + hi) / 2
        above = crit(mid, alpha) >= r
        hi = np.where(above, mid, hi)
        lo = np.where(above, lo, mid)
    t_star = (lo + hi) / 2
    with np.errstate(divide="ignore", invalid="ignore"):
        M = np.where(b1 > 0, t_star * se / b1, np.inf)
    return np.where(r <= crit(0.0, alpha), 0.0, M)

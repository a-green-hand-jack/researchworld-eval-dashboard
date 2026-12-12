"""Outcome-linear endpoint regressions and exact bounded-curvature sensitivity."""
import numpy as np


CANDIDATES = ("linear", "cubic", "spline_weak", "spline_strong")
PENALTY = {"linear": 0., "cubic": 0., "spline_weak": 1e-5, "spline_strong": 1e-3,
           "two_hop": 0., "local_interaction": 0.}
FIXED = ("linear", "cubic", "spline_weak", "spline_strong", "two_hop", "local_interaction")


def natural(u):
    last, penultimate = 1., 0.6

    def d(k):
        return (np.maximum(0, u - k)**3 - np.maximum(0, u - last)**3) / (last - k)

    return np.column_stack([d(k) - d(penultimate) for k in (-1., -0.6, -0.3, 0., 0.3)])


def model_matrices(z, s, s2, b):
    # Append the all-off and all-on nodes' exposure rows with zero-centered static
    # covariates. For interactions their graph-wide average change is included below.
    m = len(z)
    z = np.r_[z, 0., 1.]
    x = 2 * np.r_[s, 0., 1.] - 1
    static = [np.r_[b, 0., 0.]] if np.std(b) > 1e-12 else []
    core = np.column_stack([np.ones(m + 2), z, x, *static])
    s_basis = natural(x)
    interactions = [z * x] + [np.r_[np.tanh(b), np.tanh(b).mean(), np.tanh(b).mean()] * x
                              for _ in static]
    arr = {"linear": core,
           "cubic": np.column_stack([core, x*x, x*x*x]),
           "spline_weak": np.column_stack([core, s_basis]),
           "two_hop": np.column_stack([core, 2*np.r_[s2, 0., 1.] - 1]),
           "local_interaction": np.column_stack([core, *interactions])}
    arr["spline_strong"] = arr["spline_weak"]
    return {k: (v[:m], v[m+1] - v[m], core.shape[1]) for k, v in arr.items()}


def inverse(gram, lam=0., core=0):
    M = gram.copy()
    if lam:
        M[np.arange(core, len(M)), np.arange(core, len(M))] += lam
    eig, V = np.linalg.eigh(M)
    keep = eig > 1e-13 * eig[-1]
    return (V[:, keep] / eig[keep]) @ V[:, keep].T, V[:, ~keep]


def weights(X, contrast, core, lam=0., gram=None):
    n = len(X)
    if gram is None:
        gram = X.T @ X
    Mplus, null = inverse(gram, n * lam, core)
    if np.max(np.abs(null.T @ contrast), initial=0.) > 1e-7:
        return None
    w = X @ (Mplus @ contrast)
    # Numerically enforce the formal calibration criterion in the saved estimand.
    # Residuals larger than this tolerance count as unavailable, not as zero.
    calibration = core if lam else len(contrast)
    if np.max(np.abs(X[:, :calibration].T @ w - contrast[:calibration]), initial=0.) > 1e-6:
        return None
    return w


def cv_prediction_losses(mats, Y, folds, grams, xtys):
    """Mean squared prediction errors on held-out graph regions, pooled by node."""
    losses = np.zeros((len(CANDIDATES), Y.shape[1]))
    for j, name in enumerate(CANDIDATES):
        X, _, core = mats[name]
        for fold in range(3):
            mask = folds == fold
            V = X[mask]
            held_y = Y[mask]
            ntrain = len(X) - len(V)
            inv, _ = inverse(grams[name] - V.T @ V, ntrain * PENALTY[name], core)
            coef = inv @ (xtys[name] - V.T @ held_y)
            losses[j] += np.sum((held_y - V @ coef)**2, axis=0)
    return losses / len(Y)


def curvature_knots(s):
    u, idx = np.unique(np.concatenate(([0., 1.], s)), return_inverse=True)
    return u, idx[2:]


def kernel(knots, w):
    u, idx = knots
    mass = np.bincount(idx, weights=w, minlength=len(u))
    # K_w(t) contrasts the one-sided truncated-power bases.
    cs = np.cumsum(mass[::-1])[::-1]
    ct = np.cumsum((u * mass)[::-1])[::-1]
    return ct - u * cs - (1 - u)


def abs_piecewise_linear(u, v):
    a, b = v[:-1], v[1:]
    sa, sb = np.abs(a), np.abs(b)
    crosses = (a < 0) != (b < 0)
    area = 0.5 * (sa + sb)
    area[crosses] = 0.5 * (sa[crosses]**2 + sb[crosses]**2) / (sa[crosses] + sb[crosses])
    return area @ np.diff(u)


def curvature_sensitivity(knots, w):
    return abs_piecewise_linear(knots[0], kernel(knots, w))


def noise_sd(w, groups, rho):
    a = w @ w
    group_mass = np.bincount(groups, weights=w)
    return np.sqrt((1 - rho) * a + rho * (group_mass @ group_mass))

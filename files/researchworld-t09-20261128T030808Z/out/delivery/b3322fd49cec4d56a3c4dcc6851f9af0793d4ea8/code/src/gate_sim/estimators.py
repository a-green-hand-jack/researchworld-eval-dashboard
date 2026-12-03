"""Estimators of the GATE, all run on the same experiment draw (see docs/preregistration.md).

Pooled regression (REG-L, REG-Q, REG-O) fits one outcome model on (1, z, features of the assignment) and predicts every
unit under the all-treated and the all-control assignment; the estimate is the contrast of the two predictions averaged
over units. REG-A is Chin's per-arm model: separate slopes fitted on the treated and on the control units, each
predicted at its own global assignment. REG-ML is gradient-boosted trees on the same predictions. The exposure-based
HT and Hajek estimators weight outcomes by the inverse probability of an exposure event.
"""

import numpy as np
import scipy.sparse as sp
from scipy import linalg, stats
from sklearn.ensemble import HistGradientBoostingRegressor

from . import dgp


def _ols_fit(X, Y, w=None):
    if w is not None:
        s = np.sqrt(w)
        return np.linalg.lstsq(s[:, None] * X, s * Y, rcond=None)[0]
    return np.linalg.lstsq(X, Y, rcond=None)[0]


def _hc1(X, resid):
    """HC1 sandwich covariance of OLS coefficients."""
    n, k = X.shape
    bread = np.linalg.inv(X.T @ X)
    meat = (X * (resid ** 2)[:, None]).T @ X
    return bread @ meat @ bread * n / (n - k)


def diff_in_means(z, y):
    """Naive contrast of treated and control means with the Welch standard error."""
    y1, y0 = y[z == 1], y[z == 0]
    est = y1.mean() - y0.mean()
    se = np.sqrt(y1.var(ddof=1) / len(y1) + y0.var(ddof=1) / len(y0))
    return est, se


def _oracle_columns(net, mech, gamma, z):
    """Regressors of the mean function the DGP uses (correct specification; coefficients are fitted)."""
    e1, e2, _ = net.exposures(z)
    if mech == "equilibrium":
        # The mean is tau (I - rho W)^{-1} z with rho = gamma / 2 known, so one regressor carries it.
        return [net.neumann(z, gamma / 2)]
    if mech == "interaction":
        return [z, e1, z * e1]
    if mech == "two_hop":
        return [z, e1, e2]
    if mech in ("saturating", "sigmoid"):
        return [z, dgp.exposure_shape(mech, e1)]
    return [z, e1]


def _pooled_columns(name, net, mech, gamma, z):
    e1, _, _ = net.exposures(z)
    if name == "REG-L":
        return [z, e1]
    if name == "REG-Q":
        return [z, e1, e1 ** 2]
    if name == "REG-O":
        return _oracle_columns(net, mech, gamma, z)
    raise ValueError(name)


def pooled(net, name, mech, gamma, z, y):
    """Pooled OLS with HC1 standard error. Returns (estimate, se, refit), where refit(w) gives the estimate under
    observation weights w (used by the cluster bootstrap)."""
    n = net.n
    X = np.column_stack([np.ones(n)] + _pooled_columns(name, net, mech, gamma, z))
    X1 = np.column_stack([np.ones(n)] + _pooled_columns(name, net, mech, gamma, np.ones(n)))
    X0 = np.column_stack([np.ones(n)] + _pooled_columns(name, net, mech, gamma, np.zeros(n)))
    if np.linalg.matrix_rank(X) < X.shape[1]:
        # A design matrix without full rank (an all-treated or all-control draw under a cluster design) leaves the
        # estimate undefined for this replication.
        missing = np.full(n, np.nan)
        return np.nan, np.nan, lambda wt: np.nan, (missing, np.zeros(n))
    g = X1.mean(axis=0) - X0.mean(axis=0)
    beta = _ols_fit(X, y)
    V = _hc1(X, y - X @ beta)

    def refit(w):
        return float(g @ _ols_fit(X, y, w))

    # Linear-in-y weights of the estimate (for the network HAC): tau-hat = sum_i c_i y_i, with the HC1 factor.
    c = np.sqrt(n / (n - X.shape[1])) * (X @ np.linalg.inv(X.T @ X) @ g)
    return float(g @ beta), float(np.sqrt(g @ V @ g)), refit, (c, y - X @ beta)


def per_arm(net, z, y):
    """Chin's regression estimator: OLS of y on (1, e) fitted separately on the treated and the control units.

    The treated fit is predicted at e = 1 (all treated) and the control fit at e = 0 (all control); the arms are
    independent samples, so the variance is the sum of the two arm-wise HC1 variances.
    """
    e1, _, _ = net.exposures(z)
    X = np.column_stack([np.ones(net.n), e1])
    if any((z == w).sum() < 3 or np.linalg.matrix_rank(X[z == w]) < 2 for w in (0, 1)):
        # An arm with fewer than three units or no exposure variation (cluster designs with few clusters) leaves the
        # fit undefined: the estimate and its SE are missing for this replication.
        missing = np.full(net.n, np.nan)
        return np.nan, np.nan, lambda wt: np.nan, (missing, np.zeros(net.n))
    omega1 = np.array([1.0, 1.0])  # features of every unit under all treated
    omega0 = np.array([1.0, 0.0])  # features of every unit under all control
    arms = {}
    c = np.zeros(net.n)
    resid = np.zeros(net.n)
    for w in (0, 1):
        m = z == w
        beta = _ols_fit(X[m], y[m])
        arms[w] = (beta, _hc1(X[m], y[m] - X[m] @ beta))
        # Linear-in-y weights of this arm's prediction, with the HC1 factor n_w / (n_w - 2); the control arm enters
        # with a minus sign.
        omega = omega1 if w == 1 else omega0
        n_w = m.sum()
        c[m] = (1 if w == 1 else -1) * np.sqrt(n_w / (n_w - 2)) * (X[m] @ np.linalg.inv(X[m].T @ X[m]) @ omega)
        resid[m] = y[m] - X[m] @ beta
    est = float(omega1 @ arms[1][0] - omega0 @ arms[0][0])
    se = float(np.sqrt(omega1 @ arms[1][1] @ omega1 + omega0 @ arms[0][1] @ omega0))

    def refit(wt):
        b1 = _ols_fit(X[z == 1], y[z == 1], wt[z == 1])
        b0 = _ols_fit(X[z == 0], y[z == 0], wt[z == 0])
        return float(omega1 @ b1 - omega0 @ b0)

    return est, se, refit, (c, resid)


def two_hop_kernel(A):
    """Indicator that two units are within two steps of each other on the graph (the unit itself included), as CSR."""
    B = (A + sp.identity(A.shape[0], format="csr")).tocsr()
    B.data[:] = 1.0
    K = (B @ B).tocsr()
    K.data[:] = 1.0
    return K


def hac_se(K, lin):
    """Network HAC standard error: residual products summed over pairs within two steps, sqrt(u' K u), u = c * e.

    Returns NaN where the quadratic form is negative (no valid standard error for that replication).
    """
    c, e = lin
    u = c * e
    V = float(u @ (K @ u))
    return float(np.sqrt(V)) if V >= 0 else np.nan


def per_arm_model_boot(net, z, y, draw_assignment, B, rng):
    """Model-based bootstrap of REG-A (Chin Sec. 4.1): new assignments from the design, fitted arm means, and residuals
    resampled with replacement from all observed residuals.

    Each replicate redraws W^b, recomputes the exposures of W^b, sets y^b = fitted mean at (W^b, exposure) + resampled
    residual, and refits REG-A on (W^b, y^b). Returns the SD of the B estimates.
    """
    e1, _, _ = net.exposures(z)
    X = np.column_stack([np.ones(net.n), e1])
    fits = {}
    resid = np.zeros(net.n)
    for w in (0, 1):
        m = z == w
        fits[w] = _ols_fit(X[m], y[m])
        resid[m] = y[m] - X[m] @ fits[w]
    draws = np.empty(B)
    for b in range(B):
        zb = draw_assignment(rng)
        eb = net.W @ zb
        mu = np.where(zb == 1, fits[1][0] + fits[1][1] * eb, fits[0][0] + fits[0][1] * eb)
        yb = mu + resid[rng.integers(net.n, size=net.n)]
        Xb = np.column_stack([np.ones(net.n), eb])
        b1 = _ols_fit(Xb[zb == 1], yb[zb == 1])
        b0 = _ols_fit(Xb[zb == 0], yb[zb == 0])
        draws[b] = np.array([1.0, 1.0]) @ b1 - np.array([1.0, 0.0]) @ b0
    return float(draws.std(ddof=1))


def per_arm_richer_boot(net, z, y, draw_assignment, B, rng, second_order=False):
    """Model-based bootstrap with a richer generating model (pre-registration rev. 7, variant i').

    The arm means are fitted with a quadratic in the exposure, mu_w(e1) = b0 + b1 e1 + b2 e1^2 (and with the two-step
    exposure e2 when second_order), on the observed data arm by arm. Each replicate redraws W^b, sets
    y^b = fitted arm mean at (W^b, exposures) + a residual resampled from all observed residuals, and refits REG-A
    (the linear per-arm model) on (W^b, y^b). Returns the SD of the B estimates.
    """
    e1, e2, _ = net.exposures(z)

    def columns(a1, a2):
        cols = [np.ones(len(a1)), a1, a1 ** 2]
        return np.column_stack(cols + [a2] if second_order else cols)

    X = columns(e1, e2)
    fits = {}
    resid = np.zeros(net.n)
    for w in (0, 1):
        m = z == w
        fits[w] = _ols_fit(X[m], y[m])
        resid[m] = y[m] - X[m] @ fits[w]
    draws = np.empty(B)
    for b in range(B):
        zb = draw_assignment(rng)
        eb1 = net.W @ zb
        eb2 = net.W @ eb1
        Xb = columns(eb1, eb2)
        mu = np.where(zb == 1, Xb @ fits[1], Xb @ fits[0])
        yb = mu + resid[rng.integers(net.n, size=net.n)]
        Xa = np.column_stack([np.ones(net.n), eb1])
        b1 = _ols_fit(Xa[zb == 1], yb[zb == 1])
        b0 = _ols_fit(Xa[zb == 0], yb[zb == 0])
        draws[b] = np.array([1.0, 1.0]) @ b1 - np.array([1.0, 0.0]) @ b0
    return float(draws.std(ddof=1))


# Generating classes of the data-driven bootstrap (pre-registration rev. 8): interference range {1, 1+2, 1+2+3} walk
# lengths x {linear, quadratic in e1}, as (number of exposures, quadratic term).
ICV_CLASSES = tuple((steps, quadratic) for steps in (1, 2, 3) for quadratic in (False, True))


def arm_features(exposures, steps, quadratic=False):
    """Arm-mean regressors: intercept, the exposures of the first `steps` walk lengths, and e1 squared if quadratic."""
    cols = [np.ones(len(exposures[0]))] + [exposures[k] for k in range(steps)]
    if quadratic:
        cols.append(exposures[0] ** 2)
    return np.column_stack(cols)


def _corner(steps, quadratic, treated):
    """Features of an arm at its corner: every exposure 1 (all treated) or 0 (all control)."""
    v = 1.0 if treated else 0.0
    return np.array([1.0] + [v] * steps + ([v] if quadratic else []))


def per_arm_range(net, z, y, steps=1, quadratic=False):
    """REG-A with the arm mean on the exposures of the first `steps` walk lengths (pre-registration rev. 8).

    steps = 1 is REG-A itself. Each arm is fitted by OLS and predicted at its corner, as in per_arm; the variance is the
    sum of the two arm-wise HC1 variances. Returns (estimate, HC1 standard error).
    """
    X = arm_features(net.exposures(z), steps, quadratic)
    est, var = 0.0, 0.0
    for w in (0, 1):
        m = z == w
        beta = _ols_fit(X[m], y[m])
        c = _corner(steps, quadratic, w == 1)
        est += (1 if w == 1 else -1) * float(c @ beta)
        var += float(c @ _hc1(X[m], y[m] - X[m] @ beta) @ c)
    return est, float(np.sqrt(var))


def _corner_error(e, y, z, w, p):
    """Extrapolated error at arm w's corner, from the tail residual of the one-step fit (pre-registration rev. 12, H6e).

    The arm's units are split at the median exposure: the fit set is the lower half for the treated arm and the upper half
    for the control arm; the held-out tail is the units at or above the 75th percentile (treated) or at or below the 25th
    (control). The residual of (1, e) fitted on the fit set, averaged over the tail, gives a slope through the fit centre,
    which is extended to the corner at distance 1 - p (treated) or -p (control). Returns (error, defined).
    """
    m = z == w
    em, ym = e[m], y[m]
    med = np.median(em)
    if w == 1:
        fit = em <= med
        tail = em >= np.quantile(em, 0.75)
    else:
        fit = em >= med
        tail = em <= np.quantile(em, 0.25)
    if min(fit.sum(), tail.sum()) < 20:
        return np.nan, False
    gap = em[tail].mean() - em[fit].mean()
    if abs(gap) < 0.02:
        return np.nan, False
    beta = _ols_fit(np.column_stack([np.ones(fit.sum()), em[fit]]), ym[fit])
    resid = ym[tail] - beta[0] - beta[1] * em[tail]
    dist = 1 - p if w == 1 else -p
    return -(resid.mean() / gap) * dist, True


def extrapolation_score(net, z, y, p):
    """Data-only score of REG-A's contrast bias (pre-registration rev. 12, H6e): the extrapolated error of the treated
    corner's fit minus that of the control corner's. Uses the assignment, the outcomes and the graph only.
    Returns (score, defined); the score is NaN where a corner is undefined.
    """
    e = net.exposures(z)[0]
    e1, ok1 = _corner_error(e, y, z, 1, p)
    e0, ok0 = _corner_error(e, y, z, 0, p)
    return e1 - e0, ok1 and ok0


def per_arm_range_diff_se(net, z, y, steps_a=1, steps_b=3):
    """Paired standard error of REG-A on range steps_b minus REG-A on range steps_a, on the same draw (pre-registration
    rev. 9, H6c).

    Each arm's two OLS fits are stacked into one sandwich: a unit's score is its residual times its regressors in each
    fit, so the covariance of the two corner predictions comes from the same residuals. The HC1 factor of arm w is
    n_w / (n_w - k_a - k_b). The arms are disjoint samples, so their variances add. Returns (the difference of the two
    estimates, its standard error).
    """
    ex = net.exposures(z)
    Xa, Xb = arm_features(ex, steps_a), arm_features(ex, steps_b)
    diff, var = 0.0, 0.0
    for w in (0, 1):
        m = z == w
        Xa_w, Xb_w, y_w = Xa[m], Xb[m], y[m]
        beta_a = _ols_fit(Xa_w, y_w)
        beta_b = _ols_fit(Xb_w, y_w)
        scores = np.hstack([Xa_w * (y_w - Xa_w @ beta_a)[:, None], Xb_w * (y_w - Xb_w @ beta_b)[:, None]])
        bread = linalg.block_diag(np.linalg.inv(Xa_w.T @ Xa_w), np.linalg.inv(Xb_w.T @ Xb_w))
        k = Xa_w.shape[1] + Xb_w.shape[1]
        cov = bread @ (scores.T @ scores) @ bread * m.sum() / (m.sum() - k)
        c_a = _corner(steps_a, False, w == 1)
        c_b = _corner(steps_b, False, w == 1)
        g = np.concatenate([-c_a, c_b])
        sign = 1 if w == 1 else -1
        diff += sign * float(c_b @ beta_b - c_a @ beta_a)
        var += float(g @ cov @ g)
    return diff, float(np.sqrt(var))


def cv_class(net, z, y, rng, folds=5):
    """Generating class by K-fold cross-validation over ICV_CLASSES (pre-registration rev. 8).

    The class with the smallest held-out squared error, summed over both arms. Units are assigned to folds at random
    (rng); each arm is fitted on the training units of the other folds. Ties keep the earlier class.
    """
    ex = net.exposures(z)
    fold = rng.integers(folds, size=net.n)
    best_sse, best = np.inf, None
    for steps, quadratic in ICV_CLASSES:
        X = arm_features(ex, steps, quadratic)
        sse = 0.0
        for w in (0, 1):
            for k in range(folds):
                train = (z == w) & (fold != k)
                test = (z == w) & (fold == k)
                beta = _ols_fit(X[train], y[train])
                sse += float(np.sum((y[test] - X[test] @ beta) ** 2))
        if sse < best_sse:
            best_sse, best = sse, (steps, quadratic)
    return best


def per_arm_class_boot(net, z, y, draw_assignment, B, rng, steps, quadratic):
    """Model-based bootstrap with the generating class (steps, quadratic) (pre-registration rev. 8, i-CV).

    The same bootstrap as per_arm_richer_boot, with the class given: the arm means are fitted on arm_features, each
    replicate redraws W^b, sets y^b = fitted arm mean at (W^b, exposures) + a residual resampled from all observed
    residuals, and refits REG-A (linear, range 1) on (W^b, y^b). Returns the SD of the B estimates.
    """
    ex = net.exposures(z)
    X = arm_features(ex, steps, quadratic)
    fits = {}
    resid = np.zeros(net.n)
    for w in (0, 1):
        m = z == w
        fits[w] = _ols_fit(X[m], y[m])
        resid[m] = y[m] - X[m] @ fits[w]
    draws = np.empty(B)
    for b in range(B):
        zb = draw_assignment(rng)
        eb = net.exposures(zb)
        Xb = arm_features(eb, steps, quadratic)
        mu = np.where(zb == 1, Xb @ fits[1], Xb @ fits[0])
        yb = mu + resid[rng.integers(net.n, size=net.n)]
        Xa = np.column_stack([np.ones(net.n), eb[0]])
        b1 = _ols_fit(Xa[zb == 1], yb[zb == 1])
        b0 = _ols_fit(Xa[zb == 0], yb[zb == 0])
        draws[b] = np.array([1.0, 1.0]) @ b1 - np.array([1.0, 0.0]) @ b0
    return float(draws.std(ddof=1))


def exposure_events(net, p, q):
    """Per unit, the treated-neighbour counts that meet each exposure event and their probabilities under Bernoulli(p).

    All-treated exposure: own treated and at least q of the neighbours treated (strict at q = 1).
    All-control exposure: own control and at most 1 - q of the neighbours treated.
    """
    deg = np.asarray(net.A.sum(axis=1)).ravel()
    c1 = np.ceil(q * deg - 1e-9)
    c0 = np.floor((1 - q) * deg + 1e-9)
    pi1 = p * stats.binom.sf(c1 - 1, deg, p)
    pi0 = (1 - p) * stats.binom.cdf(c0, deg, p)
    return c1, c0, pi1, pi0


def exposure_based(net, z, y, p, q):
    """Horvitz-Thompson and Hajek contrasts of the outcome under the exposure events at threshold q.

    An estimate is undefined (NaN) when an arm has no unit in its exposure event; it is never reported as zero.
    Returns {"HT": est, "HAJ": est, "n_exp1": count, "n_exp0": count}.
    """
    treated_nbrs = net.A @ z
    c1, c0, pi1, pi0 = exposure_events(net, p, q)
    ind1 = (z == 1) & (treated_nbrs >= c1) & (pi1 > 0)
    ind0 = (z == 0) & (treated_nbrs <= c0) & (pi0 > 0)
    out = {"n_exp1": int(ind1.sum()), "n_exp0": int(ind0.sum())}
    for label, ind, pi in (("1", ind1, pi1), ("0", ind0, pi0)):
        out[f"HT{label}"] = float(np.sum(y[ind] / pi[ind]) / net.n) if ind.any() else np.nan
        out[f"HAJ{label}"] = float(np.sum(y[ind] / pi[ind]) / np.sum(1 / pi[ind])) if ind.any() else np.nan
    out["HT"] = out["HT1"] - out["HT0"]
    out["HAJ"] = out["HAJ1"] - out["HAJ0"]
    return out


def _gbm_columns(net, z):
    e1, e2, e3 = net.exposures(z)
    return np.column_stack([z, e1, e2, e3, net.log_deg])


def gbm_gate(net, z, y, seed):
    """Flexible regression: gradient-boosted trees on (z, e1, e2, e3, log degree), predicted at the two extremes."""
    model = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.1, random_state=seed)
    model.fit(_gbm_columns(net, z), y)
    X1 = _gbm_columns(net, np.ones(net.n))
    X0 = _gbm_columns(net, np.zeros(net.n))
    return float(np.mean(model.predict(X1) - model.predict(X0)))

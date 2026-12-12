"""Reporters of the score of a tuned system, computed from the outcome log of a search.

A log is a masked outcome matrix Yobs [n, M] (float; NaN = (question, config) pair not evaluated), the list of
evaluated configs and the selected config. Every reporter returns (estimate, lo, hi) for the accuracy of the
selected config on fresh questions, 95% two-sided unless noted. All are deterministic given the rng.
"""
import numpy as np
from scipy import stats

Z975 = 1.959963984540054


def wilson(k, n, alpha=0.05):
    z = stats.norm.ppf(1 - alpha / 2)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def r0_naive(Y, sel):
    """R0: search-set score of the winner with a binomial (Wilson) interval."""
    y = Y[:, sel]
    y = y[~np.isnan(y)]
    n = len(y)
    lo, hi = wilson(y.sum(), n)
    return y.mean(), lo, hi


def r1_holdout(Yfull_fn, n, frac, rng, select):
    """R1: hold out a fraction of the search questions for reporting. Needs a callback to re-run the search on the
    remaining questions; see replicate.py (the holdout part is scored on the held-out questions only)."""
    raise NotImplementedError


def cov_of_means(Yc):
    """Covariance of the vector of config means given complete outcomes Yc [n, K]: Sigma / n."""
    n = Yc.shape[0]
    return np.cov(Yc, rowvar=False, ddof=1).reshape(Yc.shape[1], Yc.shape[1]) / n


# ----- R3 trace-based reporters (need a complete log: all K configs on all n questions) -----

def r3a_oob(Yc, sel, rng, B=200, binary=True):
    """R3(a): Efron-style optimism correction by re-selection on bootstrap resamples, scored on the out-of-bag questions.
    optimism = mean_b [ S_b(c_b*) - S_oob_b(c_b*) ]  ;  estimate = S(sel) - optimism."""
    n, K = Yc.shape
    S = Yc.mean(0)
    opt = []
    for _ in range(B):
        idx = rng.integers(0, n, n)
        oob = np.setdiff1d(np.arange(n), idx)
        if len(oob) < 5:
            continue
        sb = Yc[idx].mean(0)
        cb = _argmax_tb(sb, rng)
        opt.append(sb[cb] - Yc[oob, cb].mean())
    o = float(np.mean(opt))
    est = S[sel] - o
    # no valid analytic interval: use the binomial half-width of the naive interval recentred on the corrected estimate
    if binary:
        lo, hi = wilson(S[sel] * n, n)
        hw = (hi - lo) / 2
    else:
        hw = Z975 * Yc[:, sel].std(ddof=1) / np.sqrt(n)
    return est, est - hw, est + hw


def _argmax_tb(s, rng):
    m = s.max()
    ties = np.flatnonzero(s >= m - 1e-12)
    return ties[rng.integers(len(ties))] if len(ties) > 1 else ties[0]


def eb_shrink(Yc, sel, return_parts=False, tau="mom"):
    """R3(b): empirical-Bayes shrinkage of the selected config using the paired noise covariance of the logged configs.
    d_c = S_c - mean_j S_j  ~  N(delta_c, Sd);  delta_c ~ N(0, tau^2).  tau^2 by marginal ML on d (centred space).
    estimate = Sbar + posterior mean of delta_sel; interval = posterior sd (+ noise of Sbar), Gaussian.
    tau="mom": tau^2 by the unbiased moment estimator (var of the centred means minus the mean sampling variance); this is the
    reporter R3b. tau="ml": tau^2 by marginal likelihood (reporter R3bml): with K of the order of n/2 the sample covariance
    has eigen-directions in which the centred means carry almost no variance, the likelihood then drives tau^2 to ~0 and the
    estimator over-shrinks (bias, under-coverage; see RESULTS.md), which is why the moment estimator is the default."""
    n, K = Yc.shape
    S = Yc.mean(0)
    Sig = cov_of_means(Yc)
    Pm = np.eye(K) - np.ones((K, K)) / K
    Sd = Pm @ Sig @ Pm
    d = Pm @ S
    # marginal likelihood of d ~ N(0, tau2 * Pm + Sd) restricted to the (K-1)-dim centred subspace
    w, U = np.linalg.eigh(Sd)
    keep = np.arange(1, K)  # drop the null direction (ones)
    U = U[:, keep]
    Sc = U.T @ Sd @ U
    Sc = Sc + (1e-9 * float(np.trace(Sc)) / (K - 1) + 1e-14) * np.eye(K - 1)   # jitter: duplicated configs give a singular covariance
    dc = U.T @ d
    def nll(t2):
        C = t2 * np.eye(K - 1) + Sc
        sgn, ld = np.linalg.slogdet(C)
        return 0.5 * (ld + dc @ np.linalg.solve(C, dc))
    grid = np.concatenate([[0.0], np.logspace(-7, -1.2, 60)])
    vals = [nll(t) for t in grid]
    t2 = grid[int(np.argmin(vals))] if tau == "ml" else max(float(d @ d) / (K - 1) - float(np.trace(Sd)) / (K - 1), 0.0)
    C = t2 * np.eye(K - 1) + Sc
    # posterior of delta (in the centred subspace): mean = t2 * U C^-1 dc ; cov = t2 I - t2^2 C^-1
    post_mean = t2 * (U @ np.linalg.solve(C, dc))
    post_cov = U @ (t2 * np.eye(K - 1) - t2 ** 2 * np.linalg.inv(C)) @ U.T
    sbar_var = np.ones(K) @ Sig @ np.ones(K) / K ** 2
    est = S.mean() + post_mean[sel]
    sd = np.sqrt(max(post_cov[sel, sel], 0) + sbar_var)
    out = (est, est - Z975 * sd, est + Z975 * sd)
    return (out, t2) if return_parts else out


def r3c_conditional(Yc, sel, alpha=0.05, hybrid_beta=None, rng=None, B=2000):
    """R3(c): inference for the winner conditional on being selected (Lee et al. polyhedral lemma; Andrews-Kitagawa-McCloskey
    style hybrid when hybrid_beta is given). S ~ N(theta, Sig) with Sig the logged paired covariance of means.
    Returns (median-unbiased estimate, lo, hi) for theta_sel."""
    n, K = Yc.shape
    S = Yc.mean(0)
    Sig = cov_of_means(Yc)
    s2 = Sig[sel, sel]
    if s2 <= 1e-14:
        return S[sel], S[sel], S[sel]
    sd = np.sqrt(s2)
    # truncation limits for eta'S, eta = e_sel, conditional on the residual Z = S - Sig eta/(s2) * S_sel
    b = Sig[:, sel] / s2
    Zres = S - b * S[sel]
    # selection event: S_sel >= S_j for all j  <=>  Zres_j + b_j t <= Zres_sel + b_sel t  with b_sel = 1, Zres_sel = 0
    #   (b_j - 1) t <= -Zres_j   for t = S_sel
    lo_t, hi_t = -np.inf, np.inf
    for j in range(K):
        if j == sel:
            continue
        a = b[j] - 1.0  # <= 0 up to rounding
        c = -Zres[j]
        if a < -1e-12:      # t >= c / a  (dividing by negative flips)
            lo_t = max(lo_t, c / a)
        elif a > 1e-12:
            hi_t = min(hi_t, c / a)
        # a ~ 0: perfectly correlated with sel; constraint is on the residual only
    # outcomes are counts/n, so ties with the runner-up are common: continuity correction of half a count
    lo_t = lo_t - 0.5 / n if np.isfinite(lo_t) else lo_t
    t = S[sel]
    if hybrid_beta is not None:
        # first-stage: simultaneous bound |S_c - theta_c|/sd_c <= q_beta for all c (bootstrap of max-t), restricts theta_sel
        q = max_t_quantile(Yc, 1 - hybrid_beta, rng if rng is not None else np.random.default_rng(0), B)
        r_lo, r_hi = S[sel] - q * sd, S[sel] + q * sd
        a2 = (alpha - hybrid_beta) / (1 - hybrid_beta)
    else:
        a2 = alpha
        r_lo, r_hi = -np.inf, np.inf

    def cdf(mu):  # P(S_sel <= t | selection, theta_sel = mu), truncated normal on [lo_t, hi_t]
        lo_z = (lo_t - mu) / sd if np.isfinite(lo_t) else -np.inf
        hi_z = (hi_t - mu) / sd if np.isfinite(hi_t) else np.inf
        z = (t - mu) / sd
        # numerically stable truncated-normal CDF via log survival when in the upper tail
        return _tn_cdf(z, lo_z, hi_z)

    def solve(target, lo, hi):  # find mu with cdf(mu) = target; cdf is decreasing in mu
        f = lambda mu: cdf(mu) - target
        a_, b_ = lo, hi
        fa, fb = f(a_), f(b_)
        if fa < 0:
            return a_
        if fb > 0:
            return b_
        for _ in range(80):
            m = 0.5 * (a_ + b_)
            if f(m) > 0:
                a_ = m
            else:
                b_ = m
        return 0.5 * (a_ + b_)

    L, U = t - 12 * sd, t + 12 * sd
    lo_ci = solve(1 - a2 / 2, L, U)
    hi_ci = solve(a2 / 2, L, U)
    med = solve(0.5, L, U)
    if hybrid_beta is not None:
        lo_ci, hi_ci = max(lo_ci, r_lo), min(hi_ci, r_hi)
        lo_ci, hi_ci = min(lo_ci, hi_ci), max(lo_ci, hi_ci)
    return med, lo_ci, hi_ci


def _tn_cdf(z, lo_z, hi_z):
    """CDF at z of a standard normal truncated to [lo_z, hi_z]."""
    ln = stats.norm.logcdf
    # use survival function for upper-tail stability
    def mass(a, b):
        if a > 0:
            return stats.norm.sf(a) - stats.norm.sf(b)
        return stats.norm.cdf(b) - stats.norm.cdf(a)
    denom = mass(lo_z, hi_z)
    if denom <= 1e-300:
        return 0.5
    zc = min(max(z, lo_z), hi_z)
    return mass(lo_z, zc) / denom


def max_t_quantile(Yc, q, rng, B=2000):
    """Multiplier-bootstrap quantile of max_c |S_c - mean-centred| / se_c over the logged configs (R3(d) critical value)."""
    n, K = Yc.shape
    X = Yc - Yc.mean(0)
    se = X.std(0, ddof=1) / np.sqrt(n)
    se = np.where(se < 1e-9, 1e-9, se)
    w = rng.standard_normal((B, n))
    T = np.abs(w @ X / n) / se
    return float(np.quantile(T.max(1), q))


def r3d_simultaneous(Yc, sel, rng, B=2000, alpha=0.05):
    """R3(d): simultaneous interval valid for every logged config at once; reported for the selected config.
    Uses the two-sided max-t critical value (so the winner's interval is the simultaneous band)."""
    n, K = Yc.shape
    S = Yc.mean(0)
    se = Yc[:, sel].std(ddof=1) / np.sqrt(n)
    q = max_t_quantile(Yc, 1 - alpha, rng, B)
    return S[sel], S[sel] - q * se, S[sel] + q * se

"""Reporting protocols.  Each takes a Trace (and alpha) and returns dict(point, lo2, hi2, lo1):
point estimate of the selected config's accuracy, two-sided (1-alpha) interval, one-sided (1-alpha) lower bound.
Trace-based protocols use only trace.X / trace.obs (item-level outcomes of every evaluated config on the search items)."""
import numpy as np
from scipy.stats import norm
from scipy.special import log_ndtr

def stats(tr):
    """per-config mean, SE (sample, per observed items), residuals (zero where unobserved)."""
    cnt = tr.obs.sum(1)
    m = tr.X.sum(1) / cnt
    res = (tr.X - m[:, None]) * tr.obs
    var = (res ** 2).sum(1) / np.maximum(cnt - 1, 1)
    se = np.sqrt(np.maximum(var, 1e-12) / cnt)
    # guard against zero variance (all 0 or all 1): use Agresti-style floor
    se = np.maximum(se, np.sqrt(0.25 / (cnt + 4)) * 0.0 + 1e-6)
    return m, se, res, cnt

def naive(tr, alpha):
    m, se, _, _ = stats(tr); j = tr.sel
    z2, z1 = norm.ppf(1 - alpha / 2), norm.ppf(1 - alpha)
    return dict(point=m[j], lo2=m[j] - z2 * se[j], hi2=m[j] + z2 * se[j], lo1=m[j] - z1 * se[j])

def bonferroni(tr, alpha):
    m, se, _, _ = stats(tr); j = tr.sel; E = len(m)
    z2, z1 = norm.ppf(1 - alpha / (2 * E)), norm.ppf(1 - alpha / E)
    return dict(point=m[j], lo2=m[j] - z2 * se[j], hi2=m[j] + z2 * se[j], lo1=m[j] - z1 * se[j])

def _maxt_quantiles(tr, alpha, rng, B=1000):
    """multiplier-bootstrap quantile of max_c |t_c| and max_c t_c; t_c = (mean_c - theta_c)/se_c over the evaluated configs.
    Items shared across configs -> correlation handled by common multipliers.  Partial traces: only observed items enter."""
    m, se, res, cnt = stats(tr)
    W = rng.standard_normal((B, res.shape[1]))
    T = (W @ res.T) / (cnt * se)[None, :]          # [B, E]
    return (np.quantile(np.abs(T).max(1), 1 - alpha), np.quantile(T.max(1), 1 - alpha))

def maxt(tr, alpha, rng, B=1000):
    m, se, _, _ = stats(tr); j = tr.sel
    q2, q1 = _maxt_quantiles(tr, alpha, rng, B)
    return dict(point=m[j], lo2=m[j] - q2 * se[j], hi2=m[j] + q2 * se[j], lo1=m[j] - q1 * se[j])

def eb_shrink(tr, alpha):
    """empirical-Bayes (normal-normal) shrinkage toward the mean of the evaluated configs; tau^2 from the trace by method of moments
    with the sampling covariance of the means taken from the item-level residuals (full traces only)."""
    m, se, res, cnt = stats(tr); j = tr.sel; E = len(m)
    if E < 3:
        return naive(tr, alpha)
    n = cnt.max()
    C = (res @ res.T) / (n * (n - 1.0))               # sampling covariance of the means
    noise = (np.trace(C) - C.sum() / E) / (E - 1)
    tau2 = max(np.var(m, ddof=1) - noise, 1e-8)
    s2 = C[j, j] - 2 * C[j].mean() + C.mean()          # variance of (m_j - mean m) noise part ~ use own variance
    s2 = se[j] ** 2
    Bw = s2 / (s2 + tau2)
    mu = m.mean()
    post = mu + (1 - Bw) * (m[j] - mu)
    psd = np.sqrt((1 - Bw) * s2)
    z2, z1 = norm.ppf(1 - alpha / 2), norm.ppf(1 - alpha)
    return dict(point=post, lo2=post - z2 * psd, hi2=post + z2 * psd, lo1=post - z1 * psd)

# ---- Andrews-Kitagawa-McCloskey conditional / hybrid inference on the winner (Gaussian polyhedral conditioning) ----
def _trunc_limits(m, C, j):
    """limits [a,b] for Y_j given Y_j >= Y_c for all c, with Z = Y - (C[:,j]/C[j,j]) Y_j independent of Y_j."""
    E = len(m); sjj = C[j, j]
    cj = C[:, j] / sjj
    Z = m - cj * m[j]
    a_c = 1 - cj                                      # constraint: Y_j * a_c >= Z_c
    lo, hi = -np.inf, np.inf
    for c in range(E):
        if c == j: continue
        if a_c[c] > 1e-10: lo = max(lo, Z[c] / a_c[c])
        elif a_c[c] < -1e-10: hi = min(hi, Z[c] / a_c[c])
    return lo, hi

def _logF(y, theta, s, a, b):
    """log of truncated normal CDF P_theta(Y<=y | a<=Y<=b); vectorised over theta."""
    la, ly, lb = log_ndtr((a - theta) / s), log_ndtr((y - theta) / s), log_ndtr((b - theta) / s)
    num = ly + np.log1p(-np.exp(np.minimum(la - ly, -1e-12)))
    den = lb + np.log1p(-np.exp(np.minimum(la - lb, -1e-12)))
    return num - den

def _cond_lower(y, s, a, b, level, hybrid_c=None):
    """lower confidence bound theta_L with F_{theta_L}(y)=level (quantile-unbiased); level = 1-alpha'.  If hybrid_c given,
    truncation additionally restricted to Y <= theta + hybrid_c*s (projection event)."""
    lo, hi = y - 14 * s, y + 14 * s
    for _ in range(60):
        mid = (lo + hi) / 2
        aa, bb = a, b
        if hybrid_c is not None:
            bb = min(b, mid + hybrid_c * s)
        if not (aa < y <= bb + 1e-12):
            f = 0.0 if y <= aa else 1.0
        else:
            f = np.exp(_logF(y, mid, s, aa, bb))
        # F decreasing in theta: if F(mid) > level, theta too small
        if f > level: lo = mid
        else: hi = mid
    return (lo + hi) / 2

def _jitter_means(tr, m, n):
    """Continuity randomisation for the conditional (AKM) inference.  Means of 0/1 outcomes live on the lattice k/n, so the winner ties
    with the runner-up with positive probability (about 0.14 at n=200, K=32, p=0.3, independent configs; measured in DESIGN section 9 as 0.13-0.14) while the truncated-normal conditioning needs a continuous
    statistic (a tie gives a degenerate truncation interval).  Each mean gets an independent U(-1/(2n), 1/(2n)) jitter (width = one lattice
    step, so jitter never reorders values that differ); among configs tied at the maximum the jitters are re-assigned in sorted order so that
    the config that the search selected (random tie-break) keeps the largest jitter.  The jitter is drawn from a generator seeded by the
    trace itself so the other protocols' random streams are untouched."""
    g = np.random.default_rng(int(np.abs(tr.X).sum() * 1000 + tr.sel * 7919 + 17) % (2 ** 32))
    u = (g.random(len(m)) - 0.5) / n
    j = tr.sel
    top = np.flatnonzero(m >= m.max() - 1e-12)
    if len(top) > 1:
        vals = np.sort(u[top]); rest = [c for c in top if c != j]
        u[j] = vals[-1]; u[rest] = vals[:-1][g.permutation(len(rest))]
    return m + u

def akm(tr, alpha, rng, hybrid=True, B=1000, jitter=True):
    """conditional (hybrid=False) / hybrid one-sided lower bound and two-sided interval (union of tails alpha/2 each) for the winner's accuracy.
    point = median-unbiased estimator (conditional CDF = 0.5).  jitter=True applies the continuity randomisation of `_jitter_means` (default);
    jitter=False is the version of the first run (ties give a degenerate interval) and is kept only to reproduce the superseded numbers."""
    m, se, res, cnt = stats(tr); j = tr.sel; E = len(m)
    if E < 2 or tr.obs.sum() != tr.obs.size:
        return naive(tr, alpha)
    n = cnt.max()
    if jitter: m = _jitter_means(tr, m, n)
    C = (res @ res.T) / (n * (n - 1.0))
    a, b = _trunc_limits(m, C, j)
    s = np.sqrt(C[j, j]); y = m[j]
    if hybrid:
        beta = alpha / 10
        cb1 = _maxt_quantiles(tr, beta, rng, B)[1]
        a2 = alpha - beta; lvl = 1 - a2 / (1 - beta)
        L1 = max(_cond_lower(y, s, a, b, 1 - (alpha - beta) / (1 - beta), cb1), y - cb1 * s)
        cb2 = _maxt_quantiles(tr, beta, rng, B)[0]
        lo2 = max(_cond_lower(y, s, a, b, 1 - ((alpha / 2) - beta / 2) / (1 - beta / 2), cb2), y - cb2 * s)
        # upper by symmetry: theta_U with F=alpha'' ; implemented by reflecting
        U = -_cond_lower(-y, s, -b, -a, 1 - ((alpha / 2) - beta / 2) / (1 - beta / 2), cb2)
        hi2 = min(U, y + cb2 * s)
        pt = _cond_lower(y, s, a, b, 0.5)
        return dict(point=pt, lo2=lo2, hi2=hi2, lo1=L1)
    L1 = _cond_lower(y, s, a, b, 1 - alpha)
    lo2 = _cond_lower(y, s, a, b, 1 - alpha / 2)
    hi2 = -_cond_lower(-y, s, -b, -a, 1 - alpha / 2)
    return dict(point=_cond_lower(y, s, a, b, 0.5), lo2=lo2, hi2=hi2, lo1=L1)


def ladder(tr, n):
    """Ladder (Blum & Hardt 2015) applied to the evaluation order of the trace (full traces): step eta = n^(-1/3) on the loss;
    report the rounded best-so-far.  Returns (reported accuracy, index into E of the config that set the last reported value)."""
    eta = n ** (-1 / 3)
    loss = 1 - tr.X.mean(1)
    Rt, last = 1.0, None
    for t in range(len(loss)):
        if loss[t] < Rt - eta:
            Rt, last = round(loss[t] / eta) * eta, t
    if last is None: last = int(np.argmin(loss)); Rt = 1.0 - 0.0
    return 1 - Rt, last

def tt_bias(tr, rng, folds=5):
    """Tibshirani & Tibshirani (2009) bias estimate for the max of a CV curve, in accuracy units (>=0): mean over folds of
    [acc_k(best-on-fold-k) - acc_k(overall best)] using the evaluated configs (full traces)."""
    n = tr.X.shape[1]; idx = rng.permutation(n); parts = np.array_split(idx, folds)
    accs = np.stack([tr.X[:, p].mean(1) for p in parts], 1)       # [E, folds]
    cbar = int(np.argmax(accs.mean(1)))
    return float(np.mean(accs.max(0) - accs[cbar]))

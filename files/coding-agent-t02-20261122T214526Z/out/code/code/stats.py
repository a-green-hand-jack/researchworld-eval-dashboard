"""Small statistics helpers (bootstrap, censored medians, OLS slopes)."""
import numpy as np

RNG_SEED = 12345


def cens_median(t, cap=np.inf):
    """Median of t where NaN = censored (treated as +inf). Returns nan if the median is censored."""
    t = np.asarray(t, float)
    t = np.where(np.isnan(t), np.inf, t)
    m = np.median(t)
    return np.nan if not np.isfinite(m) else m


def boot_ci(x, fn, n_boot=2000, alpha=0.05, seed=RNG_SEED):
    """Percentile bootstrap CI of fn(resampled x) over units in x (1-D array). NaN results are dropped and counted."""
    rng = np.random.RandomState(seed)
    x = np.asarray(x, float)
    vals = []
    for _ in range(n_boot):
        v = fn(x[rng.randint(0, len(x), len(x))])
        vals.append(v)
    vals = np.array(vals, float)
    ok = np.isfinite(vals)
    if ok.sum() < 0.9 * n_boot:
        return (np.nan, np.nan)
    return tuple(np.quantile(vals[ok], [alpha / 2, 1 - alpha / 2]))


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def ols_slope(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    xm = x.mean()
    return ((x - xm) * (y - y.mean())).sum() / ((x - xm) ** 2).sum()


def strat_boot_slope(groups, n_boot=4000, alpha=0.05, seed=RNG_SEED):
    """groups: dict level(x value, already logged) -> 1-D array of y (logged) of independent runs.
    Stratified bootstrap (resample runs within each level) of the OLS slope of y on x using all runs.
    Returns (slope, lo, hi). Conservative w.r.t. paired splits across levels."""
    rng = np.random.RandomState(seed)
    xs = sorted(groups)

    def slope(gs):
        X = np.concatenate([[x] * len(gs[x]) for x in xs]); Y = np.concatenate([gs[x] for x in xs])
        return ols_slope(X, Y)

    s0 = slope({x: np.asarray(groups[x], float) for x in xs})
    vals = []
    for _ in range(n_boot):
        gs = {x: np.asarray(groups[x], float)[rng.randint(0, len(groups[x]), len(groups[x]))] for x in xs}
        vals.append(slope(gs))
    lo, hi = np.quantile(vals, [alpha / 2, 1 - alpha / 2])
    return s0, lo, hi

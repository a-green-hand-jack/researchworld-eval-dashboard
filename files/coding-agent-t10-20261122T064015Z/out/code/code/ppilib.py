"""Estimators for the mean of Y from labeled (Y, f) and unlabeled f, with CLT intervals.

All intervals have the form est +/- Z * se.  Conventions (ddof=0 for standard deviations, power tuning
lambda clipped to [0,1], pooled variance of the predictions over labeled+unlabeled) follow ppi-python v0.2.3
(`ppi_mean_ci`), which is checked numerically in code/check_against_ppi_py.py.
"""
import numpy as np
from scipy.stats import norm
from sklearn.isotonic import IsotonicRegression

Z = norm.ppf(0.975)


# ---------------------------------------------------------------- core PPI++ machinery
def lam_hat(Y, gL, gU):
    """Power-tuning parameter of PPI++ for the mean (same formula as ppi_py._calc_lam_glm, clip=True)."""
    n, N = len(Y), len(gU)
    cov = np.mean((Y - Y.mean()) * (gL - gL.mean()))
    var = np.var(np.concatenate([gL, gU]), ddof=1)
    if var <= 0:
        return 0.0
    return float(np.clip(cov / ((1.0 + n / N) * var), 0.0, 1.0))


def ppi_est(Y, gL, gU, lam):
    """PPI++ point estimate and CLT standard error for 'predictions' gL (labeled) and gU (unlabeled)."""
    n, N = len(Y), len(gU)
    est = lam * gU.mean() + np.mean(Y - lam * gL)
    se = np.sqrt(np.var(lam * gU) / N + np.var(Y - lam * gL) / n)
    return est, se


def classical(Y, fL, fU):
    return Y.mean(), Y.std() / np.sqrt(len(Y))


def ppi(Y, fL, fU):
    return ppi_est(Y, fL, fU, 1.0)


def ppipp(Y, fL, fU):
    lam = lam_hat(Y, fL, fU)
    return ppi_est(Y, fL, fU, lam) + (lam,)


# ---------------------------------------------------------------- post-stratified PPI (Fisch et al. style)
def strat_ppi(Y, fL, fU, B=5):
    """Post-stratified PPI (lambda=1): B equal-mass strata of the UNLABELED predictions; stratum weights pi_b=N_b/N from
    the unlabeled set; theta_hat = mean_U(f) + sum_b pi_b mean_{L_b}(Y - f);
    var = Var_U(f)/N + sum_b pi_b^2 Var_{L_b}(Y-f)/n_b.  (v1 of this function, which used pooled strata/proportions
    and dropped the between-stratum term, under-covered; see DESIGN.md RULE_CHANGES.)"""
    N = len(fU)
    edges = np.quantile(fU, np.linspace(0, 1, B + 1)[1:-1])
    bL, bU = np.searchsorted(edges, fL, side="right"), np.searchsorted(edges, fU, side="right")
    pi = np.bincount(bU, minlength=B) / N
    est, var = fU.mean(), fU.var() / N
    for b in range(B):
        mL = bL == b
        nb = mL.sum()
        if nb < 2:
            return np.nan, np.nan
        r = Y[mL] - fL[mL]
        est += pi[b] * r.mean()
        var += pi[b] ** 2 * r.var() / nb
    return est, np.sqrt(var)


# ---------------------------------------------------------------- calibrators f -> E[Y | f]
def fit_iso(f, y):
    ir = IsotonicRegression(increasing="auto", out_of_bounds="clip").fit(f, y)
    return ir.predict


def fit_bin(f, y, B=10):
    """Equal-mass bins on the training predictions, bin means; B = max(2, min(10, n_train // 10))."""
    B = max(2, min(B, len(f) // 10))
    edges = np.unique(np.quantile(f, np.linspace(0, 1, B + 1)[1:-1]))
    b = np.searchsorted(edges, f, side="right")
    k = len(edges) + 1
    cnt = np.bincount(b, minlength=k)
    m = np.bincount(b, weights=y, minlength=k) / np.maximum(cnt, 1)
    m[cnt == 0] = y.mean()
    return lambda g: m[np.searchsorted(edges, g, side="right")]


def fit_poly3(f, y):
    mu, sd = f.mean(), f.std()
    if sd == 0:
        c = y.mean()
        return lambda g: np.full(len(g), c)
    lo, hi = f.min(), f.max()
    def feat(g):
        z = (np.clip(g, lo, hi) - mu) / sd
        return np.stack([np.ones_like(z), z, z * z, z ** 3], axis=1)
    beta, *_ = np.linalg.lstsq(feat(f), y, rcond=None)
    return lambda g: feat(g) @ beta


def fit_lin(f, y):
    mu, sd = f.mean(), f.std()
    if sd == 0:
        c = y.mean()
        return lambda g: np.full(len(g), c)
    b = np.mean((f - mu) * (y - y.mean())) / sd ** 2
    return lambda g: y.mean() + b * (g - mu)


CALIBRATORS = {"iso": fit_iso, "bin": fit_bin, "poly3": fit_poly3, "lin": fit_lin}


def crossfit_predictions(Y, fL, fU, fit, K, rng):
    """K-fold cross-fitted calibrated predictions. Labeled point i gets the calibrator trained on the other
    folds; unlabeled points get the average of the K fold calibrators."""
    n = len(Y)
    K = min(K, n)
    perm = rng.permutation(n)
    gL = np.empty(n)
    gU = np.zeros(len(fU))
    for idx in np.array_split(perm, K):
        tr = np.ones(n, bool)
        tr[idx] = False
        m = fit(fL[tr], Y[tr])
        gL[idx] = m(fL[idx])
        gU += m(fU)
    return gL, gU / K


def cal_crossfit(Y, fL, fU, kind="iso", K=10, rng=None, tune=True):
    gL, gU = crossfit_predictions(Y, fL, fU, CALIBRATORS[kind], K, rng)
    lam = lam_hat(Y, gL, gU) if tune else 1.0
    return ppi_est(Y, gL, gU, lam) + (lam,)


def cal_insample(Y, fL, fU, kind="iso"):
    """Ablation: calibrator fitted on all labeled data and evaluated on the same points (no cross-fitting)."""
    m = CALIBRATORS[kind](fL, Y)
    gL, gU = m(fL), m(fU)
    lam = lam_hat(Y, gL, gU)
    return ppi_est(Y, gL, gU, lam) + (lam,)


def cal_oracle(Y, fL, fU, m_true):
    """Reference only: uses a calibration function fixed in advance from the (known / population) truth."""
    gL, gU = m_true(fL), m_true(fU)
    lam = lam_hat(Y, gL, gU)
    return ppi_est(Y, gL, gU, lam) + (lam,)


# ---------------------------------------------------------------- one replicate: all methods
METHODS = ["classical", "ppi", "ppipp", "strat5", "cal_iso", "cal_iso_lam1", "cal_bin", "cal_poly3",
           "cal_lin", "cal_iso_insample", "oracle"]


def run_all(Y, fL, fU, rng, m_oracle=None, K=10):
    """Return dict method -> (est, se, lam). Methods share the data (and cal_* share fold-free structure)."""
    out = {}
    e, s = classical(Y, fL, fU); out["classical"] = (e, s, 0.0)
    e, s = ppi(Y, fL, fU); out["ppi"] = (e, s, 1.0)
    out["ppipp"] = ppipp(Y, fL, fU)
    e, s = strat_ppi(Y, fL, fU); out["strat5"] = (e, s, np.nan)
    for name, kind in [("cal_iso", "iso"), ("cal_bin", "bin"), ("cal_poly3", "poly3"), ("cal_lin", "lin")]:
        out[name] = cal_crossfit(Y, fL, fU, kind, K, np.random.default_rng(rng.integers(2**63)))
    # lambda=1 variant of the isotonic estimator (no power tuning), same folds as cal_iso would need a re-fit
    out["cal_iso_lam1"] = cal_crossfit(Y, fL, fU, "iso", K, np.random.default_rng(rng.integers(2**63)), tune=False)
    out["cal_iso_insample"] = cal_insample(Y, fL, fU, "iso")
    if m_oracle is not None:
        out["oracle"] = cal_oracle(Y, fL, fU, m_oracle)
    return out
